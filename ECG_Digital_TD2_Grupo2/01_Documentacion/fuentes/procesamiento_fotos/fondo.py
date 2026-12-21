import cv2, numpy as np
def enderezar(im, q, N=1000, M=(300,300,300,300)):
    l,t,r,b=M
    dst=np.float32([[l,t],[l+N,t],[l+N,t+N],[l,t+N]])
    Hm=cv2.getPerspectiveTransform(np.float32(q),dst)
    W,H=l+N+r,t+N+b
    out=cv2.warpPerspective(im,Hm,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
    valid=cv2.warpPerspective(np.full(im.shape[:2],255,np.uint8),Hm,(W,H),flags=cv2.INTER_NEAREST)
    return out, valid, (l,t,N)
def recortar_fondo(img, fg_rects, bg_border=40, it=6, pr_fg_rects=(), bg_mask=None):
    h,w=img.shape[:2]
    mask=np.full((h,w),cv2.GC_PR_BGD,np.uint8)
    for (x0,y0,x1,y1) in pr_fg_rects: mask[y0:y1,x0:x1]=cv2.GC_PR_FGD
    for (x0,y0,x1,y1) in fg_rects: mask[y0:y1,x0:x1]=cv2.GC_FGD
    mask[:bg_border,:]=cv2.GC_BGD; mask[-bg_border:,:]=cv2.GC_BGD; mask[:,:bg_border]=cv2.GC_BGD; mask[:,-bg_border:]=cv2.GC_BGD
    if bg_mask is not None: mask[bg_mask>0]=cv2.GC_BGD
    bgd=np.zeros((1,65),np.float64); fgd=np.zeros((1,65),np.float64)
    s=0.5; sm=cv2.resize(img,None,fx=s,fy=s,interpolation=cv2.INTER_AREA); mm=cv2.resize(mask,(sm.shape[1],sm.shape[0]),interpolation=cv2.INTER_NEAREST)
    cv2.grabCut(sm,mm,None,bgd,fgd,it,cv2.GC_INIT_WITH_MASK)
    m=np.where((mm==cv2.GC_FGD)|(mm==cv2.GC_PR_FGD),255,0).astype(np.uint8)
    m=cv2.resize(m,(w,h),interpolation=cv2.INTER_LINEAR)
    # limpiar: mayor componente + rellenar huecos
    m=(m>127).astype(np.uint8)*255
    n,lab,st,_=cv2.connectedComponentsWithStats(m)
    if n>1:
        keep=np.zeros_like(m)
        big=np.argsort(st[1:,4])[::-1]+1
        for k in big:
            if st[k,4]>=0.02*st[big[0],4]: keep[lab==k]=255
        m=keep
    cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    m=np.zeros_like(m); cv2.drawContours(m,cs,-1,255,-1)
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((7,7),np.uint8))
    return m
def componer(img, m, feather=3, pad=30):
    a=cv2.GaussianBlur(m,(0,0),feather).astype(np.float32)[...,None]/255
    out=(img.astype(np.float32)*a+255*(1-a)).astype(np.uint8)
    ys,xs=np.where(m>0); y0,y1,x0,x1=ys.min(),ys.max(),xs.min(),xs.max()
    out=out[max(0,y0-pad):y1+pad,max(0,x0-pad):x1+pad]
    return out
def recortar2(img, board, fg_extra=(), pr_extra=(), edge=25, it=6):
    """board=(x0,y0,x1,y1) cuadrado de la placa en la imagen enderezada. Fuera de la placa todo es fondo,
    salvo las zonas pr_extra (probable objeto) y fg_extra (objeto seguro)."""
    h,w=img.shape[:2]; x0,y0,x1,y1=board
    mask=np.full((h,w),cv2.GC_BGD,np.uint8)
    mask[y0-8:y1+8,x0-8:x1+8]=cv2.GC_PR_FGD
    mask[y0+edge:y1-edge,x0+edge:x1-edge]=cv2.GC_FGD
    for (a,b,c,d) in pr_extra: mask[b:d,a:c]=np.where(mask[b:d,a:c]==cv2.GC_BGD,cv2.GC_PR_FGD,mask[b:d,a:c])
    for (a,b,c,d) in fg_extra: mask[b:d,a:c]=cv2.GC_FGD
    bgd=np.zeros((1,65),np.float64); fgd=np.zeros((1,65),np.float64)
    s=0.5; sm=cv2.resize(img,None,fx=s,fy=s,interpolation=cv2.INTER_AREA); mm=cv2.resize(mask,(sm.shape[1],sm.shape[0]),interpolation=cv2.INTER_NEAREST)
    cv2.grabCut(sm,mm,None,bgd,fgd,it,cv2.GC_INIT_WITH_MASK)
    m=np.where((mm==cv2.GC_FGD)|(mm==cv2.GC_PR_FGD),255,0).astype(np.uint8)
    m=cv2.resize(m,(w,h),interpolation=cv2.INTER_LINEAR); m=(m>127).astype(np.uint8)*255
    n,lab,st,_=cv2.connectedComponentsWithStats(m); k=1+np.argmax(st[1:,4]); m=(lab==k).astype(np.uint8)*255
    cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); m=np.zeros_like(m); cv2.drawContours(m,cs,-1,255,-1)
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
    return m
