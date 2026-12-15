"""RGB888 reference for the 1-pixel/clk SCUT panorama core.

Matrices map output pixel centres to sensor coordinates. H[2,2] is positive.
The fixed datapath has no floating point after quantising the matrix.
"""
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports'
COEFF = 24
SCALE = 64
cv2.setNumThreads(4)


def round_half(x):
    return np.floor(x + .5).astype(np.int64)


def byte(x):
    return np.clip(x, 0, 255).astype(np.uint8)


def save_rgb(path, im):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), cv2.cvtColor(im, cv2.COLOR_RGB2BGR) if im.ndim == 3 else im):
        raise OSError(path)


def luma(a):
    a = a.astype(np.int32)
    return (77*a[...,0] + 150*a[...,1] + 29*a[...,2] + 128) >> 8


def qmatrix(h):
    h = np.asarray(h, dtype=np.float64).reshape(3, 3)
    if not np.isfinite(h).all() or abs(h[2,2]) < 1e-10:
        raise ValueError("invalid homography")
    a = h/h[2,2]
    if np.any(a < -32768) or np.any(a >= 32768):
        raise OverflowError('Q16.24 coefficient')
    q = round_half(a * (1 << COEFF))
    if (q >= 1 << 39).any():
        raise OverflowError('Q16.24 rounding')
    return q


def project(h, x, y, fixed=True):
    """Return (u,v,den_ok). Unsigned Q12.6 for legal fixed coordinates."""
    a = qmatrix(h) if fixed else np.asarray(h, np.float64) / h[2,2]
    x, y = np.asarray(x, dtype=np.int64 if fixed else float), np.asarray(y, dtype=np.int64 if fixed else float)
    u, v, d = [r[0]*x+r[1]*y+r[2] for r in a]
    good = d > 0
    den = np.where(good, d, 1)
    if fixed:
        return (u*SCALE+den//2)//den, (v*SCALE+den//2)//den, good & (u >= 0) & (v >= 0)
    return u/den, v/den, good & (u >= 0) & (v >= 0)


def bilinear(p00, p10, p01, p11, fx, fy, fixed=True):
    """Do not round the two horizontal dot products separately."""
    one = SCALE if fixed else 1.
    tp = np.int32 if fixed else np.float64
    fx = np.asarray(fx, dtype=tp)[...,None]
    fy = np.asarray(fy, dtype=tp)[...,None]
    a = p00*(one-fx) + p10*fx
    b = p01*(one-fx) + p11*fx
    num = a*(one-fy) + b*fy
    return byte((num+2048) >> 12) if fixed else num


def warp(src, h, shape, fixed=True, chunk=64):
    """Only edges exactly at the last pixel are allowed to replicate."""
    height, width = shape
    sy, sx = src.shape[:2]
    scale = SCALE if fixed else 1
    out = np.zeros((height, width, 3), dtype=np.uint8 if fixed else np.float64)
    valid = np.zeros((height, width), dtype=bool)
    for y in range(0, height, chunk):
        yy, xx = np.ogrid[y:min(y+chunk,height), :width]
        u, v, ok = project(h, xx, yy, fixed)
        ok &= (u <= (sx-1)*scale) & (v <= (sy-1)*scale)
        x0 = np.clip(u//scale,0,sx-1).astype(np.int32)
        y0 = np.clip(v//scale,0,sy-1).astype(np.int32)
        x1, y1 = np.minimum(x0+1,sx-1), np.minimum(y0+1,sy-1)
        result = bilinear(src[y0,x0],src[y0,x1],src[y1,x0],src[y1,x1],
                          np.where(ok,u-x0*scale,0),np.where(ok,v-y0*scale,0),fixed)
        result[~ok] = 0
        valid[y:y+chunk] = ok
        out[y:y+chunk] = result
    return out,valid


def gain_stats(left, right, valid, previous=None, fixed=True, min_count=64):
    """Pairwise channel rejection. Bootstrap on first good frame, then IIR 1/4.
    Guard band 1/8..8 covers combined 2EV and white-balance offsets."""
    ok = valid[...,None] & (left > 3) & (left < 250) & (right > 3) & (right < 250)
    axes = tuple(range(left.ndim-1))
    tp = np.int64 if fixed else np.float64
    s = np.where(ok,left,0).sum(axis=axes,dtype=tp)
    d = np.where(ok,right,0).sum(axis=axes,dtype=tp)
    n = ok.sum(axis=axes)
    old = np.full(3,256 if fixed else 1.,dtype=tp) if previous is None else np.array(previous,dtype=tp)
    if fixed:
        target = np.clip((s*256+d//2)//np.maximum(d,1),32,2048)
        new = target if previous is None else (3*old+target+2)//4
    else:
        target = np.clip(s/np.maximum(d,1),.125,8.)
        new = target if previous is None else (3*old+target)/4.
    return np.where((n >= min_count) & (d>0),new,old)


def gain_apply(right, gains, fixed=True):
    if fixed:
        return byte((right.astype(np.int32)*np.array(gains,np.int32)+128)>>8)
    return np.clip(right*gains,0.,255.)


def mix(left, right, alpha, fixed=True):
    a = np.asarray(alpha)[...,None]
    if fixed:
        a = a.astype(np.int32)
        return byte((left*(256-a)+right*a+128) >> 8)
    return left*(1.-a)+right*a


def weight(x, lo, span, fixed=True):
    if np.any(np.asarray(span) <= 0):
        raise ValueError('nonpositive blend span')
    dx = np.clip(x-lo,0,span)
    return ((dx*256 + span//2)//span).astype(np.int32) if fixed else dx/span


def energy_grid(left,right,valid,start,end,step=4):
    """Every cell is one 4x4 area. Sum of luminance error and horizontal edge error."""
    l = luma(left[:,start:end])
    r = luma(right[:,start:end])
    dl, dr = np.diff(l,axis=1,prepend=l[:,:1]), np.diff(r,axis=1,prepend=r[:,:1])
    e = np.where(valid[:,start:end],np.minimum(255,np.abs(l-r)+np.abs(dl-dr)),255)
    h,w = e.shape
    if w%step or h%step:
        e = np.pad(e,((0,(-h)%step),(0,(-w)%step)),mode='edge')
    return e.reshape(e.shape[0]//step,step,e.shape[1]//step,step).sum(axis=(1,3),dtype=np.int32)


def protect(energy):
    """Penalise high disagreement within +/-16px and one grid row of the cut."""
    near=cv2.dilate(energy.astype('float32'),np.ones((3,9),np.uint8))
    return energy + 2*near.astype(np.int32)


def dp_path(energy, margin=4, inertia=12, center=2):
    """Straight, then left then right on ties. Protect both blend edges."""
    rows,cols = energy.shape
    if cols <= 2*margin:
        raise ValueError('overlap width too small')
    x = np.arange(cols,dtype=np.int32)
    penalty = center*np.abs(x-cols//2)
    penalty[(x<margin)|(x>=cols-margin)] = 65535
    back = np.zeros_like(energy,np.int8)
    prev = np.zeros(cols,np.int32)
    for y in range(rows):
        costs = np.stack([prev, np.r_[np.int32(1<<29),prev[:-1]+inertia],
                          np.r_[prev[1:]+inertia,np.int32(1<<29)]])
        choice = np.argmin(costs,axis=0)
        back[y] = np.array([0,-1,1],dtype=np.int8)[choice]
        prev = costs[choice,x]+energy[y]+penalty
    path = np.empty(rows,np.int32)
    path[-1] = np.argmin(prev)
    for y in range(rows-1,0,-1):
        path[y-1] = path[y]+back[y,path[y]]
    return path


def blur5(a, fixed):
    """Horizontal binomial filter [1,4,6,4,1]/16, integer, replicated edges."""
    tp = np.int32 if fixed else np.float64
    p = np.pad(a.astype(tp),((0,0),(2,2),(0,0)),mode='edge')
    n = p[:,:-4]+p[:,4:]+4*(p[:,1:-3]+p[:,3:-1])+6*p[:,2:-2]
    return (n+8)>>4 if fixed else n/16


def two_band(left,right,seam,fixed=True):
    x = np.arange(left.shape[1])[None,:]
    af = weight(x, seam[:,None]-4, 8, fixed)[...,None]
    ac = weight(x, seam[:,None]-16,32,fixed)[...,None]
    low_l, low_r = blur5(left,fixed), blur5(right,fixed)
    # One final rounding after compositing signed details.
    one = 256 if fixed else 1.
    num = left*(one-af)+right*af+(low_r-low_l)*(ac-af)
    return byte((num+128)>>8) if fixed else np.clip(num,0,255)


def fuse(l, r, vl, vr, start, end, fixed=True, gains=None, path=None):
    valid = vl & vr
    if gains is None:
        gains = gain_stats(l,r,valid,fixed=fixed)
    corrected = gain_apply(r,gains,fixed)
    if path is None:
        li,ri = (l,corrected) if fixed else (byte(round_half(l)),byte(round_half(corrected)))
        grid = energy_grid(li,ri,valid,start,end)
        path = start+np.repeat(dp_path(protect(grid))*4+2,4)[:len(l)]
    x = np.arange(l.shape[1])[None,:]
    alpha = weight(x,start,end-start-1,fixed)
    base = mix(l,corrected,alpha,fixed)
    result = two_band(l,corrected,path,fixed)
    # Avoid undefined taps in exactly one valid image or at mask edges.
    safe = cv2.erode(valid.astype(np.uint8),np.ones((1,5),np.uint8)).astype(bool)
    result[~safe] = base[~safe]
    for im in (base,result):
        im[vl & ~vr] = l[vl & ~vr]
        im[vr & ~vl] = corrected[vr & ~vl]
        im[~vl & ~vr] = 0
    return dict(left=l,right=r,corrected=corrected,valid=vl|vr,overlap=valid,
                gains=gains,path=path,alpha=base,dp=result)


def render(pair,fixed=True,**kw):
    left,vl = warp(pair.left,pair.inv_l,pair.shape,fixed)
    right,vr = warp(pair.right,pair.inv_r,pair.shape,fixed)
    return fuse(left,right,vl,vr,pair.start,pair.end,fixed=fixed,**kw)


def rgb_hex(path,a):
    """One RGB888 pixel per line. Byte order RR GG BB."""
    a=np.ascontiguousarray(a,dtype=np.uint8).reshape(-1,3)
    lut=np.array([list(f'{i:02x}'.encode()) for i in range(256)],np.uint8)
    with Path(path).open('wb') as f:
        for pos in range(0,len(a),65536):
            chunk = a[pos:pos+65536]
            b=np.empty((len(chunk),7),np.uint8)
            b[:,:6]=lut[chunk].reshape(-1,6)
            b[:,6]=10
            f.write(b.tobytes())
