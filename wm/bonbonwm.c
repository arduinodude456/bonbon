/* bonbonwm - der Fenstermanager von Bonbon */
#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <X11/Xutil.h>
#include <X11/Xft/Xft.h>
#include <X11/cursorfont.h>
#include <X11/extensions/shape.h>
#include <math.h>
#include <stdint.h>
#include <X11/keysym.h>
#include <unistd.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TH 32
#define B 4
#define RAD 12   /* runde untere Ecken */
#define MAXC 128
typedef struct { Window win, frame; int x,y,w,h, ox,oy,ow,oh, snap, min, ignore, bare; Window shade, cap[2]; int shw,shh; } C;
#define IR (RAD-B)   /* Innenradius, passend zur aeusseren Rundung */
static Display *d; static Window root, check; static int sw, sh, n; static C c[MAXC]; static Window active;
static XftFont *font, *cjk; static Window dock, ghost; static Cursor cur[16];
/* Arbeitsbereich: Bildschirm ohne Leiste (oben oder unten) */
static void area(int *ay,int *ah){ XWindowAttributes a; *ay=0; *ah=sh; if(dock&&XGetWindowAttributes(d,dock,&a)&&a.map_state==IsViewable){ if(a.y<sh/2){ *ay=a.y+a.height; *ah=sh-*ay; } else *ah=a.y; } }
/* snap: 1 voll, 2 links, 3 rechts, 4-7 Ecken (ol, or, ul, ur) */
static void geom(int m,int *x,int *y,int *w,int *h){ int ay,ah; area(&ay,&ah); *x=0; *y=ay; *w=sw; *h=ah;
  if(m==2||m==4||m==6) *w=sw/2; if(m==3||m==5||m==7){ *x=sw/2; *w=sw-sw/2; } if(m==4||m==5) *h=ah/2; if(m==6||m==7){ *y=ay+ah/2; *h=ah-ah/2; } } static Atom A[17];
enum {SUP,CHECK,NAME,UTF8,CLIENTS,ACTIVE,TYPE,DOCK,DESK,HIDDEN,STATE,WMSTATE,CHANGE,PROTO,DEL,CLOSE,MOVERESIZE};
static const char *an[17]={"_NET_SUPPORTED","_NET_SUPPORTING_WM_CHECK","_NET_WM_NAME","UTF8_STRING","_NET_CLIENT_LIST","_NET_ACTIVE_WINDOW","_NET_WM_WINDOW_TYPE","_NET_WM_WINDOW_TYPE_DOCK","_NET_WM_WINDOW_TYPE_DESKTOP","_NET_WM_STATE_HIDDEN","_NET_WM_STATE","WM_STATE","WM_CHANGE_STATE","WM_PROTOCOLS","WM_DELETE_WINDOW","_NET_CLOSE_WINDOW","_NET_MOVERESIZE_WINDOW"};
static int err(Display *a, XErrorEvent *e){ (void)a;(void)e; return 0; }
static C *find(Window w){ for(int i=0;i<n;i++) if(c[i].win==w||c[i].frame==w) return &c[i]; return 0; }
static void list(void){ Window l[MAXC]; for(int i=0;i<n;i++) l[i]=c[i].win; XChangeProperty(d,root,A[CLIENTS],XA_WINDOW,32,PropModeReplace,(unsigned char*)l,n); XChangeProperty(d,root,XInternAtom(d,"_NET_CLIENT_LIST_STACKING",False),XA_WINDOW,32,PropModeReplace,(unsigned char*)l,n); }
static void state(C *k){ long s[2]={k->min?IconicState:NormalState,0}; XChangeProperty(d,k->win,A[WMSTATE],A[WMSTATE],32,PropModeReplace,(unsigned char*)s,2);
  XChangeProperty(d,k->win,A[STATE],XA_ATOM,32,PropModeReplace,(unsigned char*)&A[HIDDEN],k->min?1:0); }
static unsigned long accent(void){ unsigned long v=0xe83e8c; char path[512]; snprintf(path,sizeof path,"%s/.config/bonbon/accent",getenv("HOME")?getenv("HOME"):"");
  FILE *f=fopen(path,"r"); if(f){ unsigned long x; if(fscanf(f,"#%6lx",&x)==1) v=x; fclose(f); } return v; }
/* bare = Glaspanel: ohne Rahmen, frame ist das Fenster selbst */
static int BW(C *k){ return k->bare?0:B; }
static int TT(C *k){ return k->bare?0:TH; }
static int glass(Window w){ XClassHint h={0,0}; int r=0; if(XGetClassHint(d,w,&h)){ r=h.res_class&&!strcasecmp(h.res_class,"bonbon-glass"); if(h.res_name) XFree(h.res_name); if(h.res_class) XFree(h.res_class); } return r; }
/* untere Ecken abrunden: oberer Teil als ein Rechteck, darunter Zeile fuer Zeile schmaler */
static void shape(C *k){ int fw=k->w+2*B, fh=k->h+TH+B; XRectangle r[RAD+1]; r[0]=(XRectangle){0,0,fw,fh-RAD};
  for(int i=0;i<RAD;i++){ double y=i+0.5; int in=(int)(RAD-sqrt(RAD*RAD-y*y)+0.5); r[i+1]=(XRectangle){in,fh-RAD+i,fw-2*in,1}; }
  XShapeCombineRectangles(d,k->frame,ShapeBounding,0,0,r,RAD+1,ShapeSet,YXBanded); }
/* eigener Schatten in Fensterform (der Compositor kann nur eckige): ARGB-Fenster direkt unter dem Rahmen */
#define SR 22     /* Breite des Verlaufs */
#define SDY 6     /* Versatz nach unten */
static Visual *argb; static Colormap argbmap;
/* Innenecken: zwei kleine ARGB-Fenster ueber dem Programm, nur der Bereich ausserhalb des Kreises ist deckend */
static void over(C *k){ for(int i=0;i<2;i++) if(k->cap[i]){ XWindowChanges w; w.sibling=k->frame; w.stack_mode=Above; XConfigureWindow(d,k->cap[i],CWSibling|CWStackMode,&w); } }
static void caps_show(C *k,int on){ for(int i=0;i<2;i++) if(k->cap[i]){ if(on) XMapWindow(d,k->cap[i]); else XUnmapWindow(d,k->cap[i]); } }
static void caps(C *k,uint32_t bg){ if(!argb) return;
  for(int side=0;side<2;side++){
    if(!k->cap[side]){ XSetWindowAttributes a; a.override_redirect=True; a.colormap=argbmap; a.border_pixel=0; a.background_pixel=0;
      k->cap[side]=XCreateWindow(d,root,0,0,IR,IR,0,32,InputOutput,argb,CWOverrideRedirect|CWColormap|CWBorderPixel|CWBackPixel,&a);
      XShapeCombineRectangles(d,k->cap[side],ShapeInput,0,0,0,0,ShapeSet,Unsorted); }   /* Klicks gehen durch */
    uint32_t px[IR*IR];
    for(int j=0;j<IR;j++) for(int i=0;i<IR;i++){ double x=side?i+0.5:IR-(i+0.5), a=1-fmin(fmax(0.5-(hypot(x,j+0.5)-IR),0),1);
      uint32_t p=(uint32_t)(a*255+0.5)<<24; for(int s=0;s<24;s+=8) p|=(uint32_t)(((bg>>s)&255)*a+0.5)<<s; px[j*IR+i]=p; }
    Pixmap pm=XCreatePixmap(d,k->cap[side],IR,IR,32); GC g=XCreateGC(d,pm,0,0);
    XImage *im=XCreateImage(d,argb,32,ZPixmap,0,(char*)px,IR,IR,32,0); XPutImage(d,pm,g,im,0,0,0,0,IR,IR); im->data=0; XDestroyImage(im);
    XSetWindowBackgroundPixmap(d,k->cap[side],pm); XClearWindow(d,k->cap[side]); XFreeGC(d,g); XFreePixmap(d,pm);
    XMoveWindow(d,k->cap[side],side?k->x+B+k->w-IR:k->x+B,k->y+TH+k->h-IR); }
  over(k); if(!k->min) caps_show(k,1); }
static void under(C *k){ over(k); if(!k->shade) return; XWindowChanges w; w.sibling=k->frame; w.stack_mode=Below; XConfigureWindow(d,k->shade,CWSibling|CWStackMode,&w); }
static void shade_paint(C *k,int fw,int fh){ int W=fw+2*SR, H=fh+2*SR+SDY;
  uint32_t *px=calloc((size_t)W*H,4); if(!px) return;
  for(int y=0;y<H;y++) for(int x=0;x<W;x++){ int ix=x-SR, iy=y-SR;           /* Lage im Fenster */
    if(ix>=RAD&&ix<fw-RAD&&iy>=0&&iy<fh-RAD){ x=SR+fw-RAD-1; continue; }        /* vom Rahmen verdeckt */
    /* Abstand zum nach unten versetzten Fenster mit runden unteren Ecken */
    double cx=ix+0.5-fw/2.0, cy=iy+0.5-SDY-fh/2.0, r=cy>0?RAD:0, qx=fabs(cx)-(fw/2.0-r), qy=fabs(cy)-(fh/2.0-r);
    double dist=hypot(qx>0?qx:0,qy>0?qy:0)+fmin(fmax(qx,qy),0)-r;
    if(dist<SR) px[(size_t)y*W+x]=(uint32_t)(0.6*0.5*erfc(dist/(SR*0.45*1.414))*255)<<24; }
  Pixmap pm=XCreatePixmap(d,k->shade,W,H,32); GC g=XCreateGC(d,pm,0,0);
  XImage *im=XCreateImage(d,argb,32,ZPixmap,0,(char*)px,W,H,32,0); XPutImage(d,pm,g,im,0,0,0,0,W,H); XDestroyImage(im);
  XSetWindowBackgroundPixmap(d,k->shade,pm); XClearWindow(d,k->shade); XFreeGC(d,g); XFreePixmap(d,pm); }
static void shade(C *k){ int fw=k->w+2*B, fh=k->h+TH+B; if(!argb) return;
  if(!k->shade){ XSetWindowAttributes a; a.override_redirect=True; a.colormap=argbmap; a.border_pixel=0; a.background_pixel=0;
    k->shade=XCreateWindow(d,root,0,0,1,1,0,32,InputOutput,argb,CWOverrideRedirect|CWColormap|CWBorderPixel|CWBackPixel,&a);
    XShapeCombineRectangles(d,k->shade,ShapeInput,0,0,0,0,ShapeSet,Unsorted); under(k); }
  XMoveResizeWindow(d,k->shade,k->x-SR,k->y-SR,fw+2*SR,fh+2*SR+SDY);
  if(k->shw!=fw||k->shh!=fh){ k->shw=fw; k->shh=fh; shade_paint(k,fw,fh); }
  if(!k->min) XMapWindow(d,k->shade); }
/* ---- Zeichnen mit Kantenglaettung ---- */
static uint32_t mix(uint32_t a,uint32_t b,double t){ uint32_t r=0; for(int s=0;s<24;s+=8) r|=(uint32_t)(((a>>s)&255)*(1-t)+((b>>s)&255)*t+0.5)<<s; return 0xff000000|r; }
static double cover(double dist){ double v=0.5-dist; return v<0?0:v>1?1:v; }   /* Abstand in Pixeln -> Deckung */
static double seg(double x,double y,double x0,double y0,double x1,double y1){ double dx=x1-x0, dy=y1-y0, t=((x-x0)*dx+(y-y0)*dy)/(dx*dx+dy*dy); t=t<0?0:t>1?1:t; return hypot(x-x0-t*dx,y-y0-t*dy); }
static void put(Window w,GC g,uint32_t *px,int x,int y,int wd,int ht){ int depth=argb?32:DefaultDepth(d,0);
  XImage *im=XCreateImage(d,argb?argb:DefaultVisual(d,0),depth,ZPixmap,0,(char*)px,wd,ht,32,0); if(!im) return; XPutImage(d,w,g,im,0,0,x,y,wd,ht); im->data=0; XDestroyImage(im); }
/* Knopf 24x24: 0 schliessen, 1 maximieren, 2 minimieren */
static void knob(C *k,GC g,int kind,int cx,int cy,uint32_t bg,uint32_t fg){ uint32_t px[24*24];
  for(int j=0;j<24;j++) for(int i=0;i<24;i++){ double x=i+0.5-12, y=j+0.5-12, s; uint32_t col=mix(bg,bg,0);
    if(kind==0){ col=mix(col,0xe0475b,cover(hypot(x,y)-10)); s=fmin(seg(x,y,-4,-4,4,4),seg(x,y,-4,4,4,-4)); fg=0xffffff; }
    else if(kind==1){ double qx=fabs(x)-4, qy=fabs(y)-4; s=fabs(hypot(fmax(qx,0),fmax(qy,0))+fmin(fmax(qx,qy),0)-1); }
    else s=seg(x,y,-5,4,5,4);
    px[j*24+i]=mix(col,fg,cover(s-1)); }
  put(k->frame,g,px,cx-12,cy-12,24,24); }
/* untere Ecken: Deckung als Alphawert (vormultipliziert), das Programm liegt innerhalb des Kreises */
static void corners(C *k,GC g,int fw,int fh,uint32_t bg){ if(!argb) return; uint32_t px[RAD*RAD];
  for(int side=0;side<2;side++){ for(int j=0;j<RAD;j++) for(int i=0;i<RAD;i++){
      double x=side?i+0.5:RAD-(i+0.5), y=j+0.5, a=cover(hypot(x,y)-RAD); uint32_t p=(uint32_t)(a*255+0.5)<<24;
      for(int s=0;s<24;s+=8) p|=(uint32_t)(((bg>>s)&255)*a+0.5)<<s; px[j*RAD+i]=p; }
    put(k->frame,g,px,side?fw-RAD:0,fh-RAD,RAD,RAD); } }
static void draw(C *k){
  if(k->bare) return;
  int on=k->win==active, fw=k->w+2*B; GC g=XCreateGC(d,k->frame,0,0);
  uint32_t bg=0xff000000|(on?0x2b2b2e:0x3c3c40);
  XSetForeground(d,g,bg); XFillRectangle(d,k->frame,g,0,0,fw,k->h+TH+B);
  XSetForeground(d,g,on?0xff000000|accent():bg); XFillRectangle(d,k->frame,g,0,0,fw,2);
  corners(k,g,fw,k->h+TH+B,bg);
  caps(k,bg);
  Visual *vis=argb?argb:DefaultVisual(d,0); Colormap map=argb?argbmap:DefaultColormap(d,0);
  XftDraw *x=XftDrawCreate(d,k->frame,vis,map);
  XftColor col; XRenderColor rc={0xf000,0xf000,0xf000,0xffff}; if(!on) rc.red=rc.green=rc.blue=0xa000;
  XftColorAllocValue(d,vis,map,&rc,&col);
  char *nm=0; unsigned char *p=0; Atom t; int f; unsigned long num,left;
  if(XGetWindowProperty(d,k->win,A[NAME],0,256,False,A[UTF8],&t,&f,&num,&left,&p)==Success&&p&&num) nm=(char*)p; else XFetchName(d,k->win,&nm);
  if(nm){ XRectangle r={0,0,fw>112?fw-112:1,TH}; XftDrawSetClipRectangles(x,0,0,&r,1);
    XftFont *f=font; for(const unsigned char *c=(const unsigned char*)nm;*c;c++) if(*c>=0xE3){ f=cjk; break; } /* Chinesisch */
    XftDrawStringUtf8(x,&col,f,12,21,(FcChar8*)nm,strlen(nm)); XftDrawSetClip(x,0); }
  if(p) XFree(p); if(nm&&(char*)p!=nm) XFree(nm);
  int cx=fw-18, cy=TH/2+1; uint32_t ink=on?0xf0f0f0:0xa0a0a0;
  knob(k,g,0,cx,cy,bg,0xffffff); knob(k,g,1,cx-28,cy,bg,ink); knob(k,g,2,cx-56,cy,bg,ink);
  XftColorFree(d,vis,map,&col); XftDrawDestroy(x); XFreeGC(d,g);
}
static void place(C *k){ if(k->bare){ XMoveResizeWindow(d,k->win,k->x,k->y,k->w,k->h); return; }
  XMoveResizeWindow(d,k->frame,k->x,k->y,k->w+2*B,k->h+TH+B); XMoveResizeWindow(d,k->win,B,TH,k->w,k->h); if(!argb) shape(k); shade(k);
  XEvent e={0}; e.xconfigure.type=ConfigureNotify; e.xconfigure.event=e.xconfigure.window=k->win; e.xconfigure.x=k->x+B; e.xconfigure.y=k->y+TH; e.xconfigure.width=k->w; e.xconfigure.height=k->h;
  XSendEvent(d,k->win,False,StructureNotifyMask,&e); draw(k); }
static void focus(C *k){ Window old=active; active=k?k->win:None;
  if(k){ k->min=0; state(k); XMapWindow(d,k->frame); XRaiseWindow(d,k->frame); under(k); if(k->shade) XMapWindow(d,k->shade); XSetInputFocus(d,k->win,RevertToPointerRoot,CurrentTime); draw(k); }
  C *o=find(old); if(o&&o!=k) draw(o);
  XChangeProperty(d,root,A[ACTIVE],XA_WINDOW,32,PropModeReplace,(unsigned char*)&active,1); }
static void focustop(void){ Window r,p,*l; unsigned int num; C *best=0; if(XQueryTree(d,root,&r,&p,&l,&num)){ for(int i=(int)num-1;i>=0&&!best;i--){ C *k=find(l[i]); if(k&&!k->min&&k->frame==l[i]) best=k; } if(l) XFree(l); } focus(best); }
static void minimize(C *k){ if(k->bare&&!k->min) k->ignore++; k->min=1; state(k); XUnmapWindow(d,k->frame); if(k->shade) XUnmapWindow(d,k->shade); caps_show(k,0); if(active==k->win) focustop(); }
static void snap(C *k,int m){ if(k->bare) return; if(m){ if(!k->snap){ k->ox=k->x;k->oy=k->y;k->ow=k->w;k->oh=k->h; } int x,y,w,h; geom(m,&x,&y,&w,&h); k->x=x;k->y=y;k->w=w-2*B;k->h=h-TH-B; }
  else if(k->snap){ k->x=k->ox;k->y=k->oy;k->w=k->ow;k->h=k->oh; } k->snap=m; place(k); }
static void maximize(C *k){ snap(k,k->snap==1?0:1); }
static int zone(int x,int y){ int ay,ah; area(&ay,&ah); int l=x<=2,r=x>=sw-3,t=y<=ay+2,bt=y>=ay+ah-3;
  if(l) return y<ay+60?4:y>ay+ah-60?6:2; if(r) return y<ay+60?5:y>ay+ah-60?7:3; if(t) return x<60?4:x>sw-60?5:1; (void)bt; return 0; }
static void preview(int m){ if(!m){ XUnmapWindow(d,ghost); return; } int x,y,w,h; geom(m,&x,&y,&w,&h); XMoveResizeWindow(d,ghost,x+6,y+6,w-12,h-12); XSetWindowBackground(d,ghost,accent()); XMapRaised(d,ghost); XClearWindow(d,ghost); }
static int edges(C *k,int x,int y){ int fw=k->w+2*B, fh=k->h+TH+B, m=0; if(k->snap==1||k->bare) return 0;
  if(x<B) m|=1; if(x>=fw-B) m|=2; if(y<3) m|=4; if(y>=fh-B) m|=8; if((m&3)&&y>fh-16) m|=8; if((m&8)&&x<16) m|=1; if((m&8)&&x>fw-16) m|=2; return m; }
static void closew(C *k){ Atom *p; int num,ok=0; if(XGetWMProtocols(d,k->win,&p,&num)){ while(num--) if(p[num]==A[DEL]) ok=1; XFree(p); }
  if(!ok){ XKillClient(d,k->win); return; }
  XEvent e={0}; e.xclient.type=ClientMessage; e.xclient.window=k->win; e.xclient.message_type=A[PROTO]; e.xclient.format=32; e.xclient.data.l[0]=A[DEL]; XSendEvent(d,k->win,False,0,&e); }
static int special(Window w){ unsigned char *p=0; Atom t; int f,r=0; unsigned long num,left; if(XGetWindowProperty(d,w,A[TYPE],0,8,False,XA_ATOM,&t,&f,&num,&left,&p)==Success&&p){ if(num){ Atom a=((Atom*)p)[0]; r=a==A[DOCK]?1:a==A[DESK]?2:a==XInternAtom(d,"_NET_WM_WINDOW_TYPE_POPUP_MENU",False)?3:0; } XFree(p);} return r; }
static void manage(Window w){
  XWindowAttributes a; if(find(w)||n==MAXC||!XGetWindowAttributes(d,w,&a)||a.override_redirect) return;
  int s=special(w); if(s){ if(s==1) dock=w; XMapWindow(d,w); if(s==2) XLowerWindow(d,w); if(s==3){ XRaiseWindow(d,w); XSetInputFocus(d,w,RevertToPointerRoot,CurrentTime); } return; }
  C *k=&c[n]; memset(k,0,sizeof *k); k->win=w; int ay,ah; area(&ay,&ah); k->w=a.width>sw-2*B?sw-2*B:a.width; k->h=a.height>ah-TH-B?ah-TH-B:a.height;
  k->bare=glass(w); if(k->bare){ k->w=a.width; k->h=a.height; }
  k->x=a.x?a.x:(sw-k->w)/2+(n%5)*28; k->y=a.y?a.y:ay+(ah-k->h-TH)/2+(n%5)*28; if(!k->bare){ int fw=k->w+2*B, fh=k->h+TH+B; if(k->x+fw>sw)k->x=sw-fw; if(k->y+fh>ay+ah)k->y=ay+ah-fh; }   /* nicht unter die Leiste */
  if(k->y<ay)k->y=ay; if(k->x<0)k->x=0;
  if(k->bare){ k->frame=w; XSelectInput(d,w,PropertyChangeMask); n++;
    XGrabButton(d,AnyButton,AnyModifier,w,False,ButtonPressMask,GrabModeSync,GrabModeAsync,None,None);
    place(k); list(); focus(k); return; }
  if(argb){ XSetWindowAttributes fa; fa.colormap=argbmap; fa.border_pixel=0; fa.background_pixel=0;
    k->frame=XCreateWindow(d,root,k->x,k->y,k->w+2*B,k->h+TH+B,0,32,InputOutput,argb,CWColormap|CWBorderPixel|CWBackPixel,&fa); }
  else k->frame=XCreateSimpleWindow(d,root,k->x,k->y,k->w+2*B,k->h+TH+B,0,0,0x2b2b2e);
  XSelectInput(d,k->frame,SubstructureRedirectMask|SubstructureNotifyMask|ButtonPressMask|ButtonReleaseMask|PointerMotionMask|LeaveWindowMask|ExposureMask);
  { unsigned long one=1; if(argb) XChangeProperty(d,k->frame,XInternAtom(d,"_BONBON_SHADOW",False),XA_CARDINAL,32,PropModeReplace,(unsigned char*)&one,1); } /* picom: kein eigener Schatten */
  XSelectInput(d,w,PropertyChangeMask); XSetWindowBorderWidth(d,w,0); XAddToSaveSet(d,w);
  if(a.map_state==IsViewable) k->ignore++;
  XReparentWindow(d,w,k->frame,B,TH); n++;
  XGrabButton(d,AnyButton,AnyModifier,w,False,ButtonPressMask,GrabModeSync,GrabModeAsync,None,None);
  XMapWindow(d,w); place(k); list(); focus(k);
}
static void unmanage(C *k,int gone){ Window w=k->win; if(k->shade) XDestroyWindow(d,k->shade); for(int i=0;i<2;i++) if(k->cap[i]) XDestroyWindow(d,k->cap[i]); if(!k->bare){ if(!gone){ XReparentWindow(d,w,root,k->x,k->y); XRemoveFromSaveSet(d,w);} XDestroyWindow(d,k->frame); }
  else if(!gone) XUngrabButton(d,AnyButton,AnyModifier,w);
  int was=active==w; *k=c[--n]; list(); if(was){ active=None; focustop(); } }
/* ---- Tastenkuerzel ---- */
static KeyCode k_super[2], k_tab, k_esc, k_print, k_g, k_space;
static Window sw_list[MAXC]; static int sw_n, sw_i, switching, super_alone;
static void spawn(const char *a,const char *b,const char *c3,const char *e){ if(!fork()){ close(ConnectionNumber(d)); execlp(a,a,b,c3,e,(char*)0); _exit(1); } }
static void grab(KeyCode k,unsigned mod){ unsigned extra[4]={0,LockMask,Mod2Mask,LockMask|Mod2Mask}; if(!k) return;
  for(int i=0;i<4;i++) XGrabKey(d,k,mod|extra[i],root,True,GrabModeAsync,GrabModeAsync); }
static void keys(void){ signal(SIGCHLD,SIG_IGN);
  k_super[0]=XKeysymToKeycode(d,XK_Super_L); k_super[1]=XKeysymToKeycode(d,XK_Super_R);
  k_tab=XKeysymToKeycode(d,XK_Tab); k_esc=XKeysymToKeycode(d,XK_Escape); k_print=XKeysymToKeycode(d,XK_Print);
  grab(k_super[0],0); grab(k_super[1],0); grab(k_tab,Mod1Mask); grab(k_tab,Mod1Mask|ShiftMask);
  grab(k_esc,ControlMask|ShiftMask); grab(k_print,0); grab(k_print,ShiftMask);
  k_space=XKeysymToKeycode(d,XK_space); grab(k_space,Mod4Mask);
  k_g=XKeysymToKeycode(d,XK_g); grab(k_g,ControlMask|Mod1Mask); grab(k_g,ControlMask|Mod1Mask|Mod5Mask); }
/* beide Alt-Tasten gedrueckt? (evdev: 64 = links, 108 = rechts bzw. AltGr) */
static int bothalt(void){ char m[32]; XQueryKeymap(d,m); return (m[64/8]&(1<<(64%8)))&&(m[108/8]&(1<<(108%8))); }
static void alttab(int back){
  if(!switching){ Window r,p,*l; unsigned int num; sw_n=0;
    if(XQueryTree(d,root,&r,&p,&l,&num)){ for(int i=(int)num-1;i>=0;i--){ C *k=find(l[i]); if(k&&k->frame==l[i]&&!k->min) sw_list[sw_n++]=k->win; } if(l) XFree(l); }
    for(int i=0;i<n;i++) if(c[i].min) sw_list[sw_n++]=c[i].win;
    if(!sw_n) return; switching=1; sw_i=0; XGrabKeyboard(d,root,True,GrabModeAsync,GrabModeAsync,CurrentTime); }
  sw_i=(sw_i+(back?sw_n-1:1))%sw_n; C *k=find(sw_list[sw_i]); if(k) focus(k); }
static void keypress(XKeyEvent *q){
  if(q->keycode==k_super[0]||q->keycode==k_super[1]){ super_alone=1; return; }
  super_alone=0;
  if(q->keycode==k_space&&(q->state&Mod4Mask)){ XUngrabKeyboard(d,CurrentTime); spawn("/usr/bin/python3","/opt/bonbon/shell/palette.py",0,0); }
  else if(q->keycode==k_tab&&(q->state&Mod1Mask)) alttab(q->state&ShiftMask);
  else if(q->keycode==k_esc&&(q->state&ControlMask)&&(q->state&ShiftMask)) spawn("/usr/bin/python3","/opt/bonbon/shell/tasks.py",0,0);
  else if(q->keycode==k_g&&(q->state&ControlMask)&&bothalt()) spawn("/usr/bin/python3","/opt/bonbon/shell/egg.py",0,0);
  else if(q->keycode==k_print) spawn("/usr/bin/python3","/opt/bonbon/shell/screenshot.py",q->state&ShiftMask?"area":"full",0); }
static void keyrelease(XKeyEvent *q){
  if((q->keycode==k_super[0]||q->keycode==k_super[1])&&super_alone){ super_alone=0; spawn("pkill","-USR1","-f","shell/panel[.]py"); }
  KeySym s=XLookupKeysym(q,0);
  if(switching&&(s==XK_Alt_L||s==XK_Alt_R||s==XK_Meta_L)){ switching=0; XUngrabKeyboard(d,CurrentTime); } }
int main(void){
  if(!(d=XOpenDisplay(0))) return 1; XSetErrorHandler(err); root=DefaultRootWindow(d); sw=DisplayWidth(d,0); sh=DisplayHeight(d,0);
  for(int i=0;i<17;i++) A[i]=XInternAtom(d,an[i],False);
  font=XftFontOpenName(d,0,"Ubuntu:size=11:weight=medium");
  cjk=XftFontOpenName(d,0,"Noto Sans CJK SC:size=11"); if(!cjk) cjk=font;
  XSelectInput(d,root,SubstructureRedirectMask|SubstructureNotifyMask);
  { XVisualInfo vi; if(XMatchVisualInfo(d,DefaultScreen(d),32,TrueColor,&vi)){ argb=vi.visual; argbmap=XCreateColormap(d,root,argb,AllocNone); } }
  XDefineCursor(d,root,XCreateFontCursor(d,XC_left_ptr));
  check=XCreateSimpleWindow(d,root,-1,-1,1,1,0,0,0);
  XSetWindowAttributes ga; ga.override_redirect=True; ga.background_pixel=0xe83e8c;
  ghost=XCreateWindow(d,root,0,0,10,10,0,CopyFromParent,InputOutput,CopyFromParent,CWOverrideRedirect|CWBackPixel,&ga);
  { unsigned long op=0x55000000; XChangeProperty(d,ghost,XInternAtom(d,"_NET_WM_WINDOW_OPACITY",False),XA_CARDINAL,32,PropModeReplace,(unsigned char*)&op,1); }
  int shp[16]={0}; shp[1]=XC_left_side; shp[2]=XC_right_side; shp[4]=XC_top_side; shp[8]=XC_bottom_side; shp[5]=XC_top_left_corner; shp[6]=XC_top_right_corner; shp[9]=XC_bottom_left_corner; shp[10]=XC_bottom_right_corner;
  for(int i=0;i<16;i++) cur[i]=XCreateFontCursor(d,shp[i]?shp[i]:XC_left_ptr);
  XChangeProperty(d,root,A[CHECK],XA_WINDOW,32,PropModeReplace,(unsigned char*)&check,1);
  XChangeProperty(d,check,A[CHECK],XA_WINDOW,32,PropModeReplace,(unsigned char*)&check,1);
  XChangeProperty(d,check,A[NAME],A[UTF8],8,PropModeReplace,(unsigned char*)"bonbonwm",8);
  XChangeProperty(d,root,A[SUP],XA_ATOM,32,PropModeReplace,(unsigned char*)A,17); list();
  Window r,p,*l; unsigned int num; if(XQueryTree(d,root,&r,&p,&l,&num)){ for(unsigned i=0;i<num;i++){ XWindowAttributes a; if(XGetWindowAttributes(d,l[i],&a)&&a.map_state==IsViewable) manage(l[i]); } if(l) XFree(l); }
  keys();
  int mode=0,px=0,py=0,z=0,ed=0; C start; XEvent e;
  for(;;){ XNextEvent(d,&e); C *k;
    switch(e.type){
    case KeyPress: keypress(&e.xkey); break;
    case KeyRelease: keyrelease(&e.xkey); break;
    case MapRequest: k=find(e.xmaprequest.window); if(k) focus(k); else manage(e.xmaprequest.window); break;
    case ConfigureRequest: { XConfigureRequestEvent *q=&e.xconfigurerequest; k=find(q->window);
      if(k){ if(!k->snap){ if(q->value_mask&CWWidth)k->w=q->width; if(q->value_mask&CWHeight)k->h=q->height; } if(k->bare){ if(q->value_mask&CWX)k->x=q->x; if(q->value_mask&CWY)k->y=q->y; } place(k); }
      else { XWindowChanges w={q->x,q->y,q->width,q->height,q->border_width,q->above,q->detail}; XConfigureWindow(d,q->window,q->value_mask,&w); } } break;
    case UnmapNotify: k=find(e.xunmap.window); if(k&&e.xunmap.window==k->win){ if(k->ignore) k->ignore--; else if(e.xunmap.event==(k->bare?root:k->frame)) unmanage(k,0); } break;
    case DestroyNotify: k=find(e.xdestroywindow.window); if(k&&e.xdestroywindow.window==k->win) unmanage(k,1); break;
    case Expose: k=find(e.xexpose.window); if(k&&!e.xexpose.count) draw(k); break;
    case PropertyNotify: k=find(e.xproperty.window); if(k&&(e.xproperty.atom==A[NAME]||e.xproperty.atom==XA_WM_NAME)) draw(k); break;
    case ButtonPress: k=find(e.xbutton.window); if(!k) break;
      if(active!=k->win) focus(k); else { XRaiseWindow(d,k->frame); under(k); }
      if(e.xbutton.window==k->win){ XAllowEvents(d,ReplayPointer,CurrentTime); break; }
      { int x=e.xbutton.x, y=e.xbutton.y, fw=k->w+2*B; z=0; ed=edges(k,x,y);
        if(ed){ mode=2; k->snap=0; }
        else if(y<TH){ if(x>fw-34) closew(k); else if(x>fw-64) maximize(k); else if(x>fw-92) minimize(k);
          else { static Time last; if(e.xbutton.time-last<300) maximize(k); else mode=1; last=e.xbutton.time; } } }
      px=e.xbutton.x_root; py=e.xbutton.y_root; start=*k; break;
    case MotionNotify: k=find(e.xmotion.window); if(!k) break;
      if(!mode){ XDefineCursor(d,k->frame,cur[edges(k,e.xmotion.x,e.xmotion.y)]); break; }
      { while(XCheckTypedEvent(d,MotionNotify,&e)); int mx=e.xmotion.x_root, my=e.xmotion.y_root, dx=mx-px, dy=my-py, ay,ah; area(&ay,&ah);
        if(mode==1){
          if(abs(dx)+abs(dy)<5) break;
          if(k->snap){ /* angedocktes Fenster abziehen */ k->snap=0; k->w=k->ow; k->h=k->oh; start=*k; start.x=mx-(k->w+2*B)/2; start.y=my-TH/2; px=mx; py=my; dx=dy=0; }
          k->x=start.x+dx; k->y=start.y+dy; if(k->y<ay)k->y=ay; z=zone(mx,my); preview(z); }
        else { int w=start.w,h=start.h; k->x=start.x; k->y=start.y;
          if(ed&1) w-=dx; if(ed&2) w+=dx; if(ed&4) h-=dy; if(ed&8) h+=dy; if(w<240)w=240; if(h<120)h=120;
          if(ed&1) k->x=start.x+start.w-w; if(ed&4) k->y=start.y+start.h-h; k->w=w; k->h=h; }
        place(k); } break;
    case ButtonRelease: k=find(e.xbutton.window); preview(0); if(k&&mode==1&&z){ int ox=start.x,oy=start.y,ow=start.w,oh=start.h; snap(k,z); k->ox=ox;k->oy=oy;k->ow=ow;k->oh=oh; } if(k) XDefineCursor(d,k->frame,cur[0]); mode=0; z=0; break;
    case LeaveNotify: k=find(e.xcrossing.window); /* Zeiger verlaesst den Rand: wieder normaler Pfeil */
      if(k&&!mode&&e.xcrossing.window==k->frame) XDefineCursor(d,k->frame,cur[0]); break;
    case ClientMessage: k=find(e.xclient.window); if(!k) break;
      if(e.xclient.message_type==A[ACTIVE]) focus(k);
      else if(e.xclient.message_type==A[CHANGE]) minimize(k);
      else if(e.xclient.message_type==A[CLOSE]) closew(k);
      else if(e.xclient.message_type==A[MOVERESIZE]){ long *v=e.xclient.data.l; int fw=v[3], fh=v[4]; if(k->bare||fw<240||fh<120) break;
        if(k->min) focus(k); if(!k->snap){ k->ox=k->x; k->oy=k->y; k->ow=k->w; k->oh=k->h; } k->snap=8; /* Programm darf die Groesse nicht zuruecksetzen */ k->x=v[1]; k->y=v[2]; k->w=fw-2*B; k->h=fh-TH-B; place(k); }
      break;
    }
  }
}
