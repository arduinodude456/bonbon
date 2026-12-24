/* bonbonwm - der Fenstermanager von Bonbon */
#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <X11/Xutil.h>
#include <X11/Xft/Xft.h>
#include <X11/cursorfont.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TH 32
#define PANEL 44
#define MAXC 128
typedef struct { Window win, frame; int x,y,w,h, ox,oy,ow,oh, max, min, ignore; } C;
static Display *d; static Window root, check; static int sw, sh, n; static C c[MAXC]; static Window active;
static XftFont *font; static Atom A[16];
enum {SUP,CHECK,NAME,UTF8,CLIENTS,ACTIVE,TYPE,DOCK,DESK,HIDDEN,STATE,WMSTATE,CHANGE,PROTO,DEL,CLOSE};
static const char *an[16]={"_NET_SUPPORTED","_NET_SUPPORTING_WM_CHECK","_NET_WM_NAME","UTF8_STRING","_NET_CLIENT_LIST","_NET_ACTIVE_WINDOW","_NET_WM_WINDOW_TYPE","_NET_WM_WINDOW_TYPE_DOCK","_NET_WM_WINDOW_TYPE_DESKTOP","_NET_WM_STATE_HIDDEN","_NET_WM_STATE","WM_STATE","WM_CHANGE_STATE","WM_PROTOCOLS","WM_DELETE_WINDOW","_NET_CLOSE_WINDOW"};
static int err(Display *a, XErrorEvent *e){ (void)a;(void)e; return 0; }
static C *find(Window w){ for(int i=0;i<n;i++) if(c[i].win==w||c[i].frame==w) return &c[i]; return 0; }
static void list(void){ Window l[MAXC]; for(int i=0;i<n;i++) l[i]=c[i].win; XChangeProperty(d,root,A[CLIENTS],XA_WINDOW,32,PropModeReplace,(unsigned char*)l,n); XChangeProperty(d,root,XInternAtom(d,"_NET_CLIENT_LIST_STACKING",False),XA_WINDOW,32,PropModeReplace,(unsigned char*)l,n); }
static void state(C *k){ long s[2]={k->min?IconicState:NormalState,0}; XChangeProperty(d,k->win,A[WMSTATE],A[WMSTATE],32,PropModeReplace,(unsigned char*)s,2);
  XChangeProperty(d,k->win,A[STATE],XA_ATOM,32,PropModeReplace,(unsigned char*)&A[HIDDEN],k->min?1:0); }
static void draw(C *k){
  int on=k->win==active; GC g=XCreateGC(d,k->frame,0,0);
  XSetForeground(d,g,on?0x2b2b2e:0x3c3c40); XFillRectangle(d,k->frame,g,0,0,k->w,TH);
  XSetForeground(d,g,on?0xe83e8c:0x3c3c40); XFillRectangle(d,k->frame,g,0,0,k->w,2);
  XftDraw *x=XftDrawCreate(d,k->frame,DefaultVisual(d,0),DefaultColormap(d,0));
  XftColor col; XRenderColor rc={0xf000,0xf000,0xf000,0xffff}; if(!on) rc.red=rc.green=rc.blue=0xa000;
  XftColorAllocValue(d,DefaultVisual(d,0),DefaultColormap(d,0),&rc,&col);
  char *nm=0; unsigned char *p=0; Atom t; int f; unsigned long num,left;
  if(XGetWindowProperty(d,k->win,A[NAME],0,256,False,A[UTF8],&t,&f,&num,&left,&p)==Success&&p&&num) nm=(char*)p; else XFetchName(d,k->win,&nm);
  if(nm){ XRectangle r={0,0,k->w>112?k->w-112:1,TH}; XftDrawSetClipRectangles(x,0,0,&r,1);
    XftDrawStringUtf8(x,&col,font,12,21,(FcChar8*)nm,strlen(nm)); XftDrawSetClip(x,0); }
  if(p) XFree(p); if(nm&&(char*)p!=nm) XFree(nm);
  XSetLineAttributes(d,g,2,LineSolid,CapRound,JoinRound); XSetForeground(d,g,on?0xf0f0f0:0xa0a0a0);
  int cx=k->w-18, cy=TH/2+1;
  XSetForeground(d,g,0xe0475b); XFillArc(d,k->frame,g,cx-10,cy-10,20,20,0,360*64);
  XSetForeground(d,g,0xffffff); XDrawLine(d,k->frame,g,cx-4,cy-4,cx+4,cy+4); XDrawLine(d,k->frame,g,cx+4,cy-4,cx-4,cy+4);
  XSetForeground(d,g,on?0xf0f0f0:0xa0a0a0);
  XDrawRectangle(d,k->frame,g,cx-33,cy-5,10,10); XDrawLine(d,k->frame,g,cx-61,cy+4,cx-51,cy+4);
  XftColorFree(d,DefaultVisual(d,0),DefaultColormap(d,0),&col); XftDrawDestroy(x); XFreeGC(d,g);
}
static void place(C *k){ XMoveResizeWindow(d,k->frame,k->x,k->y,k->w,k->h+TH); XMoveResizeWindow(d,k->win,0,TH,k->w,k->h);
  XEvent e={0}; e.xconfigure.type=ConfigureNotify; e.xconfigure.event=e.xconfigure.window=k->win; e.xconfigure.x=k->x; e.xconfigure.y=k->y+TH; e.xconfigure.width=k->w; e.xconfigure.height=k->h;
  XSendEvent(d,k->win,False,StructureNotifyMask,&e); draw(k); }
static void focus(C *k){ Window old=active; active=k?k->win:None;
  if(k){ k->min=0; state(k); XMapWindow(d,k->frame); XRaiseWindow(d,k->frame); XSetInputFocus(d,k->win,RevertToPointerRoot,CurrentTime); draw(k); }
  C *o=find(old); if(o&&o!=k) draw(o);
  XChangeProperty(d,root,A[ACTIVE],XA_WINDOW,32,PropModeReplace,(unsigned char*)&active,1); }
static void focustop(void){ Window r,p,*l; unsigned int num; C *best=0; if(XQueryTree(d,root,&r,&p,&l,&num)){ for(int i=(int)num-1;i>=0&&!best;i--){ C *k=find(l[i]); if(k&&!k->min&&k->frame==l[i]) best=k; } if(l) XFree(l); } focus(best); }
static void minimize(C *k){ k->min=1; state(k); XUnmapWindow(d,k->frame); if(active==k->win) focustop(); }
static void maximize(C *k){ if(!k->max){ k->ox=k->x;k->oy=k->y;k->ow=k->w;k->oh=k->h; k->x=0;k->y=0;k->w=sw;k->h=sh-PANEL-TH; } else { k->x=k->ox;k->y=k->oy;k->w=k->ow;k->h=k->oh; } k->max=!k->max; place(k); }
static void closew(C *k){ Atom *p; int num,ok=0; if(XGetWMProtocols(d,k->win,&p,&num)){ while(num--) if(p[num]==A[DEL]) ok=1; XFree(p); }
  if(!ok){ XKillClient(d,k->win); return; }
  XEvent e={0}; e.xclient.type=ClientMessage; e.xclient.window=k->win; e.xclient.message_type=A[PROTO]; e.xclient.format=32; e.xclient.data.l[0]=A[DEL]; XSendEvent(d,k->win,False,0,&e); }
static int special(Window w){ unsigned char *p=0; Atom t; int f,r=0; unsigned long num,left; if(XGetWindowProperty(d,w,A[TYPE],0,8,False,XA_ATOM,&t,&f,&num,&left,&p)==Success&&p){ if(num){ Atom a=((Atom*)p)[0]; r=a==A[DOCK]?1:a==A[DESK]?2:a==XInternAtom(d,"_NET_WM_WINDOW_TYPE_POPUP_MENU",False)?3:0; } XFree(p);} return r; }
static void manage(Window w){
  XWindowAttributes a; if(find(w)||n==MAXC||!XGetWindowAttributes(d,w,&a)||a.override_redirect) return;
  int s=special(w); if(s){ XMapWindow(d,w); if(s==2) XLowerWindow(d,w); if(s==3){ XRaiseWindow(d,w); XSetInputFocus(d,w,RevertToPointerRoot,CurrentTime); } return; }
  C *k=&c[n]; memset(k,0,sizeof *k); k->win=w; k->w=a.width>sw?sw:a.width; k->h=a.height>sh-PANEL-TH?sh-PANEL-TH:a.height;
  k->x=a.x?a.x:(sw-k->w)/2+(n%5)*28; k->y=a.y?a.y:(sh-PANEL-k->h-TH)/2+(n%5)*28; if(k->y<0)k->y=0; if(k->x<0)k->x=0;
  k->frame=XCreateSimpleWindow(d,root,k->x,k->y,k->w,k->h+TH,0,0,0x2b2b2e);
  XSelectInput(d,k->frame,SubstructureRedirectMask|SubstructureNotifyMask|ButtonPressMask|ButtonReleaseMask|Button1MotionMask|ExposureMask);
  XSelectInput(d,w,PropertyChangeMask); XSetWindowBorderWidth(d,w,0); XAddToSaveSet(d,w);
  if(a.map_state==IsViewable) k->ignore++;
  XReparentWindow(d,w,k->frame,0,TH); n++;
  XGrabButton(d,AnyButton,AnyModifier,w,False,ButtonPressMask,GrabModeSync,GrabModeAsync,None,None);
  XMapWindow(d,w); place(k); list(); focus(k);
}
static void unmanage(C *k,int gone){ Window w=k->win; if(!gone){ XReparentWindow(d,w,root,k->x,k->y); XRemoveFromSaveSet(d,w);} XDestroyWindow(d,k->frame);
  int was=active==w; *k=c[--n]; list(); if(was){ active=None; focustop(); } }
int main(void){
  if(!(d=XOpenDisplay(0))) return 1; XSetErrorHandler(err); root=DefaultRootWindow(d); sw=DisplayWidth(d,0); sh=DisplayHeight(d,0);
  for(int i=0;i<16;i++) A[i]=XInternAtom(d,an[i],False);
  font=XftFontOpenName(d,0,"Ubuntu:size=11:weight=medium");
  XSelectInput(d,root,SubstructureRedirectMask|SubstructureNotifyMask);
  XDefineCursor(d,root,XCreateFontCursor(d,XC_left_ptr));
  check=XCreateSimpleWindow(d,root,-1,-1,1,1,0,0,0);
  XChangeProperty(d,root,A[CHECK],XA_WINDOW,32,PropModeReplace,(unsigned char*)&check,1);
  XChangeProperty(d,check,A[CHECK],XA_WINDOW,32,PropModeReplace,(unsigned char*)&check,1);
  XChangeProperty(d,check,A[NAME],A[UTF8],8,PropModeReplace,(unsigned char*)"bonbonwm",8);
  XChangeProperty(d,root,A[SUP],XA_ATOM,32,PropModeReplace,(unsigned char*)A,16); list();
  Window r,p,*l; unsigned int num; if(XQueryTree(d,root,&r,&p,&l,&num)){ for(unsigned i=0;i<num;i++){ XWindowAttributes a; if(XGetWindowAttributes(d,l[i],&a)&&a.map_state==IsViewable) manage(l[i]); } if(l) XFree(l); }
  int mode=0,px=0,py=0; C start; XEvent e;
  for(;;){ XNextEvent(d,&e); C *k;
    switch(e.type){
    case MapRequest: k=find(e.xmaprequest.window); if(k) focus(k); else manage(e.xmaprequest.window); break;
    case ConfigureRequest: { XConfigureRequestEvent *q=&e.xconfigurerequest; k=find(q->window);
      if(k){ if(!k->max){ if(q->value_mask&CWWidth)k->w=q->width; if(q->value_mask&CWHeight)k->h=q->height; } place(k); }
      else { XWindowChanges w={q->x,q->y,q->width,q->height,q->border_width,q->above,q->detail}; XConfigureWindow(d,q->window,q->value_mask,&w); } } break;
    case UnmapNotify: k=find(e.xunmap.window); if(k&&e.xunmap.window==k->win){ if(k->ignore) k->ignore--; else if(e.xunmap.event==k->frame) unmanage(k,0); } break;
    case DestroyNotify: k=find(e.xdestroywindow.window); if(k&&e.xdestroywindow.window==k->win) unmanage(k,1); break;
    case Expose: k=find(e.xexpose.window); if(k&&!e.xexpose.count) draw(k); break;
    case PropertyNotify: k=find(e.xproperty.window); if(k&&(e.xproperty.atom==A[NAME]||e.xproperty.atom==XA_WM_NAME)) draw(k); break;
    case ButtonPress: k=find(e.xbutton.window); if(!k) break;
      if(active!=k->win) focus(k); else XRaiseWindow(d,k->frame);
      if(e.xbutton.window==k->win){ XAllowEvents(d,ReplayPointer,CurrentTime); break; }
      if(e.xbutton.y<TH){ int x=e.xbutton.x;
        if(x>k->w-34) closew(k); else if(x>k->w-64) maximize(k); else if(x>k->w-92) minimize(k);
        else { static Time last; if(e.xbutton.time-last<300) maximize(k); else if(!k->max) mode=1; last=e.xbutton.time; } }
      px=e.xbutton.x_root; py=e.xbutton.y_root; start=*k; break;
    case MotionNotify: k=find(e.xmotion.window); if(k&&mode){ while(XCheckTypedEvent(d,MotionNotify,&e)); k->x=start.x+e.xmotion.x_root-px; k->y=start.y+e.xmotion.y_root-py; if(k->y<0)k->y=0; place(k);} break;
    case ButtonRelease: mode=0; break;
    case ClientMessage: k=find(e.xclient.window); if(!k) break;
      if(e.xclient.message_type==A[ACTIVE]) focus(k);
      else if(e.xclient.message_type==A[CHANGE]) minimize(k);
      else if(e.xclient.message_type==A[CLOSE]) closew(k);
      break;
    }
  }
}
