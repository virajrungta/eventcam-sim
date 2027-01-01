import sys,zipfile,csv,random,glob,os; R=str(__import__('pathlib').Path(__file__).resolve().parents[1])+'/'; sys.path.insert(0,R+'src')
import numpy as np
from multiprocessing import Pool
from scipy.ndimage import gaussian_filter,sobel
from eventcam_sim import clips as C, voxel as V
from eventcam_sim.prepare_real import key
photos={key(p):p for p in glob.glob(R+'data/caltech101/photos/*/*.jpg')}
def one(a):
    n,m=a
    e=V.read_ncaltech_bin(Z.read(m)); p=C.load_photo(photos[n]); h,w=p.shape
    t,x,y,s=e.T
    info=(w,h,x.max()+1,y.max()+1,t.min(),t.max(),len(e),s.mean())
    H,W=256,320
    g=np.hypot(sobel(gaussian_filter(np.log(p+20),1),0),sobel(gaussian_filter(np.log(p+20),1),1)); g[:3]=g[-3:]=0;g[:,:3]=g[:,-3:]=0
    G=np.fft.rfft2(g-g.mean(),(H,W)); out=[]
    for k in range(31):
        q=(t>=k*10000)&(t<(k+1)*10000)
        im=np.zeros((H,W)); np.add.at(im,(y[q],x[q]),1); im=gaussian_filter(np.minimum(im,3),.7)
        c=np.fft.irfft2(np.fft.rfft2(im)*np.conj(G),(H,W)); c=np.roll(c,(20,20),(0,1))[:41,:41]
        i,j=np.unravel_index(c.argmax(),c.shape)
        if 0<i<40 and 0<j<40:
            f=lambda a,b,d:(a-d)/(2*(a-2*b+d)+1e-12)
            out.append((j+f(c[i,j-1],c[i,j],c[i,j+1])-20,i+f(c[i-1,j],c[i,j],c[i+1,j])-20,q.sum()))
        else: out.append((np.nan,np.nan,q.sum()))
    pos=np.bincount(np.minimum(t//5000,63),minlength=64)
    return info,out,pos
def init():
    global Z; Z=zipfile.ZipFile(R+'data/real/ncaltech101.zip')
if __name__=='__main__':
    z=zipfile.ZipFile(R+'data/real/ncaltech101.zip'); mem={key(n):n for n in z.namelist() if n.lower().endswith('.bin')}
    names=[r['name'] for r in csv.DictReader(open(R+'splits/train.csv'))]; random.seed(0); names=random.sample(names,600)
    with Pool(8,init) as P: res=P.map(one,[(n,mem[n]) for n in names],8)
    I=np.array([r[0] for r in res]); O=np.array([r[1] for r in res]); B=np.array([r[2] for r in res])
    np.savez(R+'data/motion.npz',I=I,O=O,B=B,names=names)
    d=I[:,2]-I[:,0]; d2=I[:,3]-I[:,1]
    print('recorded minus photo width',np.percentile(d,[5,25,50,75,95]),'height',np.percentile(d2,[5,25,50,75,95]))
    print('tmin',np.median(I[:,4]),'tmax',np.percentile(I[:,5],[5,50,95]),'events',np.percentile(I[:,6],[5,25,50,75,95]),'on',I[:,7].mean())
    med=np.nanmedian(O,0)
    for k in range(31): print(k*10+5,'ms x %.2f y %.2f'%tuple(med[k,:2]),'events',int(med[k,2]),'spread',np.round(np.nanpercentile(O[:,k,0],[25,75]),1))
