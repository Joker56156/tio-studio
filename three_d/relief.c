// two-layer relief raymarch. gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC
#include <math.h>
#include <string.h>
typedef unsigned char u8;
static inline float cl(float x,float a,float b){return x<a?a:x>b?b:x;}
static inline float sf(const float*D,int w,int h,float u,float v){u=cl(u,0,1)*(w-1);v=cl(v,0,1)*(h-1);int x=u,y=v;if(x>w-2)x=w-2;if(y>h-2)y=h-2;float a=u-x,b=v-y;const float*p=D+y*w+x;return (p[0]*(1-a)+p[1]*a)*(1-b)+(p[w]*(1-a)+p[w+1]*a)*b;}
static inline void sc(const u8*I,int w,int h,float u,float v,float*o){u=1-fabsf(1-fabsf(u));v=1-fabsf(1-fabsf(v));u=cl(u,0,1)*(w-1);v=cl(v,0,1)*(h-1);int x=u,y=v;if(x>w-2)x=w-2;if(y>h-2)y=h-2;float a=u-x,b=v-y;const u8*p=I+3*(y*w+x),*q=p+3*w;for(int k=0;k<3;k++)o[k]=(p[k]*(1-a)+p[k+3]*a)*(1-b)+(q[k]*(1-a)+q[k+3]*a)*b;}
// window: x in +-.5625, y in +-1, plane z=0; reference eye (0,0,E)
#define HW .5625f
void render(const u8*F,const u8*B,int iw,int ih,const float*ZF,const float*ZB,const float*A,int dw,int dh,const float*cam,float E,const float*neon,float glow,const float*wall,int ww,int wh,u8*out,int W,int H){
 const float *C=cam,*R=cam+3,*U=cam+6,*N=cam+9;float fl=cam[12];
 #pragma omp parallel for schedule(dynamic,8)
 for(int j=0;j<H;j++)for(int i=0;i<W;i++){
  float sx=(i+.5f-W*.5f)/(H*.5f),sy=-(j+.5f-H*.5f)/(H*.5f),d[3];for(int k=0;k<3;k++)d[k]=R[k]*sx+U[k]*sy+N[k]*fl;
  float iz=1/d[2];d[0]*=iz;d[1]*=iz; // per unit z
  float px=C[0]-d[0]*C[2],py=C[1]-d[1]*C[2]; // hit on z=0
  int in=fabsf(px)<HW&&fabsf(py)<1; float col[3]={0,0,0},T=1;
  const int NS=110; const float z0=.75f,z1=-1.6f; float pz=z0,pd=1;
  for(int s=0;s<=NS&&T>.02f;s++){ float z=z0+(z1-z0)*s/NS; if(z<0&&!in)break;
   float x=px+d[0]*z,y=py+d[1]*z,g=E/(E-z),u=(x*g/HW+1)*.5f,v=(1-y*g)*.5f;
   if(u<-.0f||u>1||v<0||v>1){pd=1;pz=z;continue;}
   float q=z-sf(ZF,dw,dh,u,v);
   if(q<=0){ if(pd>0||s==0){ float a=pz,b=z; for(int r=0;r<6;r++){float m=.5f*(a+b);x=px+d[0]*m;y=py+d[1]*m;g=E/(E-m);u=(x*g/HW+1)*.5f;v=(1-y*g)*.5f; if(m-sf(ZF,dw,dh,u,v)>0)a=m;else b=m;}
      float gap=sf(ZF,dw,dh,u,v)-b; float al=sf(A,dw,dh,u,v); if(gap<.035f&&al>.02f){float c[3];sc(F,iw,ih,u,v,c);for(int k=0;k<3;k++)col[k]+=T*al*c[k];T*=1-al;} } }
   pd=q;pz=z; }
  if(T>.02f){ float c[3];
   if(in){ float a=.02f,b=z1; int hit=0; pz=a; for(int s=0;s<=70;s++){float z=a+(b-a)*s/70,x=px+d[0]*z,y=py+d[1]*z,g=E/(E-z),u=(x*g/HW+1)*.5f,v=(1-y*g)*.5f; if(z-sf(ZB,dw,dh,u,v)<=0){float lo=pz,hi=z;for(int r=0;r<6;r++){float m=.5f*(lo+hi);x=px+d[0]*m;y=py+d[1]*m;g=E/(E-m);u=(x*g/HW+1)*.5f;v=(1-y*g)*.5f;if(m-sf(ZB,dw,dh,u,v)>0)lo=m;else hi=m;} sc(B,iw,ih,u,v,c);hit=1;break;} pz=z;}
    if(!hit)c[0]=c[1]=c[2]=0;
   } else { float ux=(px/3.2f+1)*.5f,vy=(1-py/2.4f)*.5f; float dx=fmaxf(fabsf(px)-HW,0),dy=fmaxf(fabsf(py)-1,0),ds=sqrtf(dx*dx+dy*dy); ux-=floorf(ux);vy=cl(vy,0,1);
    int wx=ux*(ww-1),wy=vy*(wh-1);const float*w=wall+3*(wy*ww+wx); float t=ds/.045f; float core=t<1?1-.55f*fabsf(t*2-1):0; float ha=glow*(.55f*expf(-ds*4)+.05f);
    for(int k=0;k<3;k++){c[k]=w[k]*(.10f+1.5f*ha)+neon[k]*ha*.55f; if(t<1)c[k]=(neon[k]*.85f+90*core)*(.25f+.75f*glow);} }
   for(int k=0;k<3;k++)col[k]+=T*c[k]; }
  for(int k=0;k<3;k++)out[3*(j*W+i)+k]=cl(col[k],0,255);
 }}
