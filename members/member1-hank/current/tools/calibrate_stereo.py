"""Estimate view registration; no online composited image leaves the host."""
import argparse, json, time, struct, binascii
from pathlib import Path
import cv2
import numpy as np
from stitch_golden import qmatrix,COEFF,ROOT


def mono(image):
    if image.ndim==2:
        return image
    return cv2.cvtColor(image,cv2.COLOR_RGB2GRAY)


def transform(h,xy):
    xy=np.asarray(xy).reshape(-1,2)
    a=xy@h[:2,:2].T+h[:2,2]
    d=xy@h[2,:2]+h[2,2]
    return a/d[:,None]


def estimate(left,right,model='auto',band=.60,limit=2.,min_inliers=14):
    """Right to left. Reject unstructured, degenerate and implausible matches."""
    if left.shape[:2]!=right.shape[:2] or not .1 <= band <= 1.:
        raise ValueError('paired image size/band')
    h,w=left.shape[:2]
    bw=int(round(w*band))
    detector=cv2.SIFT_create(nfeatures=3500,contrastThreshold=.018)
    eq=cv2.createCLAHE(clipLimit=2.,tileGridSize=(8,8))
    a,da=detector.detectAndCompute(eq.apply(mono(left)[:,-bw:]),None)
    b,db=detector.detectAndCompute(eq.apply(mono(right)[:,:bw]),None)
    if min(len(a),len(b)) < min_inliers:
        raise ValueError('too few features, keep the last valid transform')
    matcher=cv2.BFMatcher(cv2.NORM_L2)
    def filtered(x,y):
        return {u.queryIdx:u.trainIdx for u,v in matcher.knnMatch(x,y,k=2) if u.distance < .76*v.distance}
    ab,ba=filtered(da,db),filtered(db,da)
    pairs=[(i,j) for i,j in ab.items() if ba.get(j)==i]
    if len(pairs)<min_inliers:
        raise ValueError('no mutual consensus')
    l=np.array([a[i].pt for i,_ in pairs],np.float64)+[w-bw,0]
    r=np.array([b[j].pt for _,j in pairs],np.float64)
    H,m=cv2.findHomography(r,l,cv2.RANSAC,limit,maxIters=4000,confidence=.999)
    if H is None or m is None:
        raise ValueError('homography fit failed')
    valid=m.ravel().astype(bool)
    if valid.sum()<min_inliers or valid.mean()<.32:
        raise ValueError('unreliable fit')
    spread=np.ptp(r[valid],axis=0)
    if spread[0]<w*.055 or spread[1]<h*.28:
        raise ValueError('insufficient spatial coverage')
    A,am=cv2.estimateAffine2D(r[valid],l[valid],ransacReprojThreshold=limit,refineIters=20)
    if model=='affine':
        A,am=cv2.estimateAffine2D(r,l,ransacReprojThreshold=limit,refineIters=20,maxIters=4000,confidence=.999)
    method='homography'
    if A is not None and model!='homography':
        affine=np.vstack([A,[0.,0.,1.]])
        residual=lambda t: np.percentile(np.linalg.norm(transform(t,r[valid])-l[valid],axis=1),80)
        if model=='affine' or residual(affine) <= residual(H)+.045:
            H=affine
            method='affine'
            # Score this model on its own consensus. A 3-D scene can fit a
            # local projective patch while another plane fits the affine model.
            valid=np.linalg.norm(transform(H,r)-l,axis=1)<=limit
            if valid.sum()<min_inliers or valid.mean()<.32 or np.any(np.ptp(r[valid],axis=0)<[w*.055,h*.28]):
                raise ValueError('insufficient affine consensus')
    if model=='affine' and method!='affine':
        raise ValueError('affine fit failed')
    H/=H[2,2]
    corners=np.array([[0,0],[w-1,0],[w-1,h-1],[0,h-1]],float)
    poly=transform(H,corners)
    if not np.isfinite(poly).all() or (corners@H[2,:2]+1 < .35).any():
        raise ValueError('pole in view')
    area=cv2.contourArea(poly.astype('float32'),oriented=True)
    if not (.55*w*h<area<1.65*w*h) or not cv2.isContourConvex(poly.astype('float32')):
        raise ValueError('reflected or excessively distorted fit')
    delta=transform(H,r[valid])-l[valid]
    err=np.linalg.norm(delta,axis=1)
    if np.percentile(err,95)>limit*1.1:
        raise ValueError('large reprojection residuals')
    return H,dict(matches=len(pairs),inliers=int(valid.sum()),model=method,
                  reprojection_p95=float(np.percentile(err,95)),
                  row_p95=float(np.percentile(np.abs(delta[:,1]),95)))


def board_corners(image, pattern=(9,6)):
    """Detect the inner corners of a printed/displayed chessboard."""
    ok,corners=cv2.findChessboardCornersSB(
        image,tuple(pattern),flags=cv2.CALIB_CB_NORMALIZE_IMAGE)
    if not ok:
        return None
    return corners.reshape(-1,2).astype(np.float64)


def estimate_corners(left,right,pattern=(9,6),model='homography',limit=2.):
    """Single-pair right->left H from chessboard corners.

    This is the preferred path for the printed 9x6 board: the repetitive
    checkerboard can make SIFT choose a shifted match, while the corner grid
    gives an unambiguous ordered correspondence.  Use a pose that is not later
    reused as the independent H2 test target.
    """
    if left.shape[:2]!=right.shape[:2]:
        raise ValueError('left/right chessboard image size differs')
    cl=board_corners(left,pattern)
    cr=board_corners(right,pattern)
    if cl is None or cr is None:
        raise ValueError('chessboard not found in both views')
    if len(cl)!=len(cr):
        raise ValueError('chessboard corner count differs')
    l,r=cl,cr
    # findChessboardCornersSB numbers corners in image order; if the two views
    # see the board with opposite ordering, reverse the right sequence.
    if np.dot((l[-1]-l[0]).ravel(),(r[-1]-r[0]).ravel())<0:
        r=r[::-1].copy()
    if model=='affine':
        A,m=cv2.estimateAffine2D(r,l,method=cv2.RANSAC,
            ransacReprojThreshold=limit,refineIters=20,maxIters=4000,confidence=.999)
        if A is None or m is None:
            raise ValueError('chessboard affine fit failed')
        H=np.vstack([A,[0.,0.,1.]])
        method='affine'
    else:
        H,m=cv2.findHomography(r,l,cv2.RANSAC,limit,maxIters=4000,confidence=.999)
        method='homography'
    if H is None or m is None:
        raise ValueError('chessboard homography fit failed')
    H/=H[2,2]
    valid=m.ravel().astype(bool)
    if valid.sum()<12 or valid.mean()<.5:
        raise ValueError('chessboard fit rejected too many corners')
    delta=transform(H,r[valid])-l[valid]
    err=np.linalg.norm(delta,axis=1)
    return H,dict(source='chessboard_corners',corners=int(len(l)),
                  inliers=int(valid.sum()),model=method,
                  reprojection_p95=float(np.percentile(err,95)),
                  row_p95=float(np.percentile(np.abs(delta[:,1]),95)),
                  corner_rms=float(np.sqrt(np.mean(err**2))))


def packet(matrices,sequence=0):
    """Wire order A5 5A | version sequence payload_bytes | 18 x BE signed Q16.24 | CRC-16/CCITT-FALSE."""
    coeff=np.stack([qmatrix(h) for h in matrices])
    if coeff.shape!=(2,3,3):
        raise ValueError('one pair required')
    data=b''.join(int(v).to_bytes(5,'big',signed=True) for v in coeff.ravel())
    body=bytes((1,sequence&255,len(data)))+data
    return b'\xa5\x5a'+body+struct.pack('>H',binascii.crc_hqx(body,0xffff))


def unpacket(buf):
    if len(buf)!=97 or buf[:3]!=b'\xa5\x5a\x01' or buf[4]!=90 or binascii.crc_hqx(buf[2:-2],0xffff)!=int.from_bytes(buf[-2:],'big'):
        raise ValueError('header/length/CRC mismatch')
    values=np.array([int.from_bytes(buf[p:p+5],'big',signed=True) for p in range(5,95,5)])
    return buf[3],values.reshape(2,3,3)/(1<<COEFF)


def checkerboard(left_paths,right_paths,pattern=(9,6)):
    """Multiple poses, matched, simultaneous detections. Calibrate lens intrinsics."""
    obj=np.zeros((np.prod(pattern),3),np.float32)
    obj[:,:2]=np.mgrid[:pattern[0],:pattern[1]].T.reshape(-1,2)
    points,left,right=[],[],[]
    size=None
    if len(left_paths)!=len(right_paths):
        raise ValueError('different number of camera inputs')
    for lf,rf in zip(left_paths,right_paths):
        pair=[cv2.imread(str(p),0) for p in (lf,rf)]
        if any(a is None for a in pair):
            raise ValueError('unreadable image')
        if size is None:
            size=pair[0].shape[::-1]
        if any(a.shape[::-1]!=size for a in pair):
            raise ValueError('calibration size changed')
        l,r=[cv2.findChessboardCornersSB(a,pattern,flags=cv2.CALIB_CB_NORMALIZE_IMAGE) for a in pair]
        if l[0] and r[0]:
            rl=r[1]
            if np.dot((l[1][-1]-l[1][0]).ravel(),(rl[-1]-rl[0]).ravel())<0:
                rl=rl[::-1].copy()
            points.append(obj.copy());left.append(l[1]);right.append(rl)
    if len(points)<8:
        raise ValueError(f'only {len(points)} usable board pairs, capture more poses')
    a,kl,dl,_,_=cv2.calibrateCamera(points,left,size,None,None)
    b,kr,dr,_,_=cv2.calibrateCamera(points,right,size,None,None)
    v=cv2.stereoCalibrate(points,left,right,kl,dl,kr,dr,size,flags=cv2.CALIB_FIX_INTRINSIC)
    return dict(accepted=len(points),dimensions=list(size),rms=[a,b,v[0]],K_l=kl.tolist(),K_r=kr.tolist(),
                d_l=dl.tolist(),d_r=dr.tolist(),R=v[5].tolist(),T_board_squares=v[6].tolist())


def display_maps(right_to_left, output='720p'):
    """Output -> left -> right. Preserve square pixels in the 1120 x 480 canvas.

    Match the Q24 step and integral top border in stitch_system_core.v exactly,
    including the first visible line. Re-normalize both maps in packet().
    """
    if output == 'native':
        left = np.eye(3)
    else:
        w,h={'720p':(1280,720),'1080p':(1920,1080)}[output]
        step=((1119<<COEFF)+(w-1)//2)//(w-1)
        rows=((479<<COEFF)//step)+1
        s=step/(1<<COEFF)
        left=np.array([[s,0,0],[0,s,-((h-rows)//2)*s],[0,0,1.]])
    return np.stack([left, np.linalg.inv(right_to_left) @ left])


def asset_out(H,meta,folder,output='native',sequence=0):
    folder.mkdir(parents=True,exist_ok=True)
    matrices=display_maps(H,output)
    q=np.stack([qmatrix(h) for h in matrices])
    cfg=dict(**meta,right_to_left=H.tolist(),inverse=q.tolist(),fraction_bits=COEFF,
             output=output,sequence=sequence)
    (folder/'calibration.json').write_text(json.dumps(cfg,indent=2)+'\n',encoding='utf-8')
    (folder/'parameters.bin').write_bytes(packet(matrices,sequence))
    (folder/'parameters.hex').write_text(''.join(f'{v:02x}\n' for v in packet(matrices,sequence)),encoding='ascii')
    (folder/'matrix.hex').write_text(''.join(f'{int(v)&((1<<40)-1):010x}\n' for v in q.ravel()),encoding='ascii')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('left',type=Path)
    p.add_argument('right',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--model',choices=['affine','homography','auto'],default='auto')
    p.add_argument('--band',type=float,default=.6)
    p.add_argument('--output',choices=['native','720p','1080p'],default='native',
                   help='Choose the display raster for a 640x480 stereo pair. Default: native reference canvas.')
    p.add_argument('--sequence',type=int,default=1,choices=range(256),metavar='0..255')
    p.add_argument('--pattern',type=int,nargs=2,default=(9,6))
    p.add_argument('--corners',action='store_true',
                   help='single chessboard pair: use findChessboardCornersSB instead of SIFT for right->left H')
    args=p.parse_args()
    if args.left.is_dir() and args.right.is_dir():
        a,b=[sorted(p.glob('*.png')) for p in (args.left,args.right)]
        if [f.name for f in a]!=[f.name for f in b]:
            raise ValueError('paired files need the same frame names')
        result=checkerboard(a,b,tuple(args.pattern))
        args.out.mkdir(parents=True,exist_ok=True)
        (args.out/'intrinsics.json').write_text(json.dumps(result,indent=2)+'\n')
        print('accepted',result['accepted'],'RMS',result['rms'])
    else:
        t=time.perf_counter()
        l,r=[cv2.imread(str(f),0) for f in [args.left,args.right]]
        if l is None or r is None:
            raise ValueError('unreadable left/right image')
        if args.output!='native' and l.shape!=(480,640):
            raise ValueError('board maps require a pair of 640x480 sensor frames')
        if args.corners:
            H,info=estimate_corners(l,r,tuple(args.pattern),args.model)
        else:
            H,info=estimate(l,r,args.model,args.band)
        info['seconds']=time.perf_counter()-t
        asset_out(H,info,args.out,args.output,args.sequence)
        print(info)
