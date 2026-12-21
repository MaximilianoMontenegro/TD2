import cv2, numpy as np
def cuad(pts):
    pts=pts.reshape(-1,2).astype(np.float32)
    s=pts.sum(1); d=np.diff(pts,axis=1).ravel()
    return np.array([pts[s.argmin()],pts[d.argmin()],pts[s.argmax()],pts[d.argmax()]],np.float32)
def panel(im, vmin=110):
    hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV); H,S,V=cv2.split(hsv)
    m=((H>=88)&(H<=112)&(S>=200)&(V>=200)).astype(np.uint8)*255
    m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
    n,lab,st,_=cv2.connectedComponentsWithStats(m)
    k=1+np.argmax(st[1:,4]); m=(lab==k).astype(np.uint8)*255
    cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    hull=cv2.convexHull(cs[0])
    # 4 lados: approx con epsilon creciente
    for eps in np.linspace(0.005,0.08,60):
        ap=cv2.approxPolyDP(hull,eps*cv2.arcLength(hull,True),True)
        if len(ap)==4: return cuad(ap), m
    return cuad(hull), m
# coordenadas físicas del panel azul en la pantalla 240x320 (gráfico arriba, teclas abajo)
PAN=np.float32([[0,151],[240,151],[240,307],[0,307]])
def enderezar(im, q=None, esc=2, margen=(0,0,0,0)):
    if q is None: q,_=panel(im)
    Hm=cv2.getPerspectiveTransform(q, PAN*esc)
    l,t,r,b=margen
    T=np.array([[1,0,l*esc],[0,1,t*esc],[0,0,1]],np.float64)
    out=cv2.warpPerspective(im,T@Hm,((240+l+r)*esc,(320+t+b)*esc),flags=cv2.INTER_CUBIC,borderValue=(255,255,255))
    return out, q
