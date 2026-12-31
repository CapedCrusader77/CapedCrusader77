precision highp float;
uniform vec2 R; uniform float T; uniform sampler2D HT; uniform sampler2D WORD; uniform float HOT; uniform float ZERO;
#define PI 3.14159265
mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,-s,s,c);}
float smin(float a,float b,float k){float h=max(k-abs(a-b),0.)/k;return min(a,b)-h*h*k*.25;}
float smax(float a,float b,float k){return -smin(-a,-b,k);}
float box(vec3 p,vec3 b,float r){vec3 q=abs(p)-b+r;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-r;}
float cap(vec3 p,vec3 a,vec3 b,float r){vec3 pa=p-a,ba=b-a;return length(pa-ba*clamp(dot(pa,ba)/dot(ba,ba),0.,1.))-r;}
float tor(vec3 p,float a,float b){return length(vec2(length(p.xy)-a,p.z))-b;}
float M; // material: 0 chrome, 1 hot
float gear(vec3 p,float r,float n){float a=atan(p.y,p.x),l=length(p.xy);
  float d=l-r-.13*smoothstep(-.35,.35,cos(a*n)); d=smax(d,-(l-r*.36),.08);
  float k=PI*2./6.; float b=mod(a+k*.5,k)-k*.5; vec2 q=l*vec2(cos(b),sin(b)); d=smax(d,-(length(q-vec2(r*.68,0.))-r*.17),.06);
  return smax(d,abs(p.z)-.2,.1)*.8;}
float map(vec3 p){ M=0.; float d; vec3 P0=p;
#if S==0
  { p.xy*=rot(.35); vec3 q=p; q.xz*=rot(T+.5); d=tor(q,1.42,.085); d=min(d,min(length(q-vec3(0.,1.42,0.)),length(q+vec3(0.,1.42,0.)))-.15);
    q.yz*=rot(T+1.); d=min(d,tor(q,1.1,.1)); d=min(d,min(length(q-vec3(1.1,0.,0.)),length(q+vec3(1.1,0.,0.)))-.16);
    q.xz*=rot(T*2.+.6); d=min(d,tor(q,.76,.11)); d=min(d,min(length(q-vec3(0.,.76,0.)),length(q+vec3(0.,.76,0.)))-.16);
    float e=length(p)-.36-.015*sin(T*2.); if(e<d)M=1.; return min(d,e)*.9; }
#elif S==1
  { p.xy*=rot(.1); p.xz*=rot(.55+.18*sin(T)); p.yz*=rot(-.35); vec3 a=p-vec3(-.35,.04,0.); a.xy*=rot(T/12.);
    vec3 b=p-vec3(1.13,-.52,.0); b.xy*=rot(-T/7.+.22); d=gear(a,.98,12.); float e=gear(b,.55,7.); if(e<d)M=1.; d=min(d,e); float fl=P0.y+1.2; if(fl<d){d=fl;M=2.;} return d;}
#elif S==2
  { p.xz*=rot(.45+.12*sin(T)); d=1e3; for(int i=0;i<7;i++){float x=-.1+float(i)*.3; d=min(d,cap(p,vec3(x,-.95,0.),vec3(x,.95,0.),.055));}
    d=min(d,min(cap(p,vec3(-.1,.95,0.),vec3(1.7,.95,0.),.08),cap(p,vec3(-.1,-.95,0.),vec3(1.7,-.95,0.),.08)));
    vec3 k=p-vec3(-1.25+.16*sin(T),0.,0.); k.yz*=rot(.5*sin(T)); float e=tor(k,.32,.1); e=smin(e,cap(k,vec3(.38,0.,0.),vec3(.98,0.,0.),.085),.08);
    e=smin(e,cap(k,vec3(.94,0.,0.),vec3(.94,-.26,0.),.07),.05); e=smin(e,cap(k,vec3(.74,0.,0.),vec3(.74,-.2,0.),.07),.05); if(e<d)M=1.; d=min(d,e); float fl=P0.y+1.12; if(fl<d){d=fl;M=2.;} return d;}
#elif S==3
  { p.xz*=rot(.5+.25*sin(T)); float g=.34+.2*sin(T); vec3 q=p; q.x=abs(q.x)-g; float sh=abs(length(q)-1.02)-.05; sh=smax(sh,-q.x,.04);
    vec3 n=normalize(p+1e-4); float sp=pow(abs(sin(n.x*5.+T))*abs(sin(n.y*5.+.6))*abs(cos(n.z*5.)),.8); float c=(length(p)-.42-.36*sp)*.45; if(c<sh)M=1.; d=min(sh,c); float fl=P0.y+1.14; if(fl<d){d=fl;M=2.;} return d;}
#elif S==4
  { p.y+=.1; p.xz*=rot(.72+.2*sin(T)); float row=floor(p.y/.23); vec2 br=vec2(abs(fract((abs(p.x)>abs(p.z)?p.z:p.x)/.39+.5*mod(row,2.))-.5)*.39,abs(fract(p.y/.23)-.5)*.23);
    float seam=smoothstep(.022,.0,min(.195-br.x,.115-br.y)); d=box(p,vec3(.78,.8,.78),.05)+.022*seam; vec3 q=p-vec3(0.,.86,0.); d=smin(d,box(q,vec3(.92,.12,.92),.04),.05);
    vec3 t=q-vec3(0.,.22,0.); vec2 c=floor(t.xz/.46+.5); c=clamp(c,-2.,2.); if(max(abs(c.x),abs(c.y))<1.5)c=(abs(t.x)>abs(t.z))?vec2(sign(t.x)*2.,c.y):vec2(c.x,sign(t.z)*2.);
    d=min(d,box(t-vec3(c.x*.4,0.,c.y*.4),vec3(.115,.16,.115),.03)); d=min(d,box(p+vec3(0.,.86,0.),vec3(1.05,.09,1.05),.03));
    vec3 a=p-vec3(0.,-.3,.8); float ar=max(min(length(a.xy-vec2(0.,.12))-.36,max(abs(a.x)-.36,abs(a.y+.2)-.34)),abs(a.z)-.3); d=smax(d,-ar,.03);
    float lift=.22+.22*sin(T); float e=1e3; for(int i=0;i<4;i++)e=min(e,cap(a,vec3(-.255+float(i)*.17,-.5+lift,-.12),vec3(-.255+float(i)*.17,.5,-.12),.035)); e=min(e,cap(a,vec3(-.4,-.18+lift,-.12),vec3(.4,-.18+lift,-.12),.03)); e=max(e,ar-.02); if(e<d)M=1.; d=min(d,e); float fl=P0.y+1.1; if(fl<d){d=fl;M=2.;} return d;}
#elif S==6
  { p.xz*=rot(.2*sin(T)); p.yz*=rot(-.06+.05*cos(T)); vec2 hb=vec2(R.x/R.y,1.); vec2 q=clamp(p.xy,-hb+.02,hb-.02);
    float e=texture2D(WORD,q/hb*.5+.5).r+length(p.xy-q); float k=clamp(-e/.13,0.,1.); float th=.10+.10*sqrt(k*(2.-k));
    vec2 w=vec2(e+.02,abs(p.z)-th+.02); d=min(max(w.x,w.y),0.)+length(max(w,0.))-.02; M=3.; return d*.55; }
#else
  float x=p.x/.2; float i0=floor(x+.5); d=1e3; for(int j=-1;j<=1;j++){float i=i0+float(j); if(i<-26.||i>26.)continue; float h=texture2D(HT,vec2((i+26.5)/53.,.5)).r*16.;
     float hh=.05+h*.074*(1.+.05*sin(T+i*.45)); float e=box(p-vec3(i*.2,hh-1.,0.),vec3(.072,hh,.17),.03); if(e<d){d=e;M=h>8.5?1.:0.;}}
  float f=p.y+1.04; if(f<d){d=f;M=2.;} return min(d*.6,.35);
#endif
}
vec3 nrm(vec3 p){vec3 n=vec3(0.);for(int i=0;i<4;i++){vec3 e=.5773*(2.*vec3(mod(float((i+3)/2),2.),mod(float(i/2),2.),mod(float(i),2.))-1.);n+=e*map(p+e*(.0012+ZERO));}return normalize(n);}
float soft(vec3 r,vec3 d,vec2 s){d=normalize(d);vec3 u=normalize(cross(vec3(0.,1.,.01),d)),v=cross(d,u);float z=dot(r,d);if(z<.01)return 0.;vec2 q=abs(vec2(dot(r,u),dot(r,v))/z);return (1.-smoothstep(s.x*.55,s.x,q.x))*(1.-smoothstep(s.y*.55,s.y,q.y));}
vec3 env(vec3 r){ vec3 c=mix(vec3(.02,.018,.04),vec3(.16,.13,.26),r.y*.5+.5);
  c+=vec3(2.1,2.05,2.)*soft(r,vec3(-.35,1.,.35),vec2(1.15,.42)); c+=vec3(.15,.55,1.7)*soft(r,vec3(-1.,.12,.45),vec2(.3,1.3)); c+=vec3(1.75,.18,.75)*soft(r,vec3(1.,.05,.3),vec2(.34,1.3));
  c+=vec3(1.7,.6,.12)*soft(r,vec3(.3,-.85,.6),vec2(1.1,.2)); c+=vec3(1.1,1.1,1.25)*soft(r,vec3(.35,.2,1.),vec2(.05,.9))+vec3(.5,.55,.75)*soft(r,vec3(-.5,-.15,1.),vec2(.12,.6)); c+=vec3(.3,.15,1.)*soft(r,vec3(0.,.1,-1.),vec2(1.4,.3));  vec2 w=r.xy/max(abs(r.z),.2); float slats=smoothstep(.42,.5,abs(fract(w.x*2.2)-.5))*smoothstep(.05,.35,r.y)*smoothstep(.95,.5,r.y);
  c+=slats*vec3(.55,.5,.95)*.8; c+=vec3(.28,.16,.55)*smoothstep(.09,0.,abs(r.y+.08)); c*=1.+.35*smoothstep(-.2,.9,r.y); return c;}
vec3 shade(vec3 p,vec3 rd,float m,out vec3 n,out vec3 r){ n=nrm(p); r=reflect(rd,n); float f=pow(1.-max(dot(-rd,n),0.),3.); vec3 e=env(r);
  if(m>2.5){ float k=smoothstep(-.62,.6,p.y+.12*n.y); float gl=exp(-30.*pow(fract(.5+p.x*.16+p.y*.05-T/6.2831853)-.5,2.));
    vec3 lo=mix(vec3(.075,.04,.27),vec3(.42,.03,.0),HOT), hi=mix(vec3(.50,.48,.62),vec3(.85,.22,.03),HOT);
    float side=1.-smoothstep(.55,.97,n.z); vec3 c=mix(lo,hi,k)*(.55+.45*n.z)*(1.+.55*n.y);
    c=mix(c,c*.35+e*mix(vec3(.55),vec3(.7,.25,.08),HOT),side);
    return c+e*mix(vec3(.16),vec3(.2,.08,.03),HOT)+gl*n.z*mix(vec3(.30,.26,.42),vec3(.42,.2,.06),HOT); }
  if(m>1.5)return e*vec3(.02); vec3 ir=.72+.28*cos(6.283*(f*.9+vec3(0.,.33,.67))+r*1.4); vec3 c=e*mix(ir,vec3(1.),.35)*(.8+.5*f);
  if(m>.5)c=c*vec3(1.25,.55,.28)+vec3(.3,.07,.015)+vec3(1.,.35,.1)*f*.35; float ao=clamp(map(p+n*.22)/.17,.25,1.); return c*ao;}
void main(){ vec3 col=vec3(0.); for(int s=0;s<AA;s++){ vec2 o=AA==1?vec2(0.):vec2(mod(float(s),2.),floor(float(s)*.5))*.5-.25; vec2 u=(gl_FragCoord.xy+o-.5*R)/R.y; vec3 ro,rd;
  if(S==5){ro=vec3(0.,.6,8.6);rd=normalize(vec3(u-vec2(0.,.19),-2.42));} else {ro=vec3(0.,0.,S==0?4.6:S==6?6.:4.9);if(S==0)u.x-=.62;rd=normalize(vec3(u,S==1?-1.62:S==4?-1.36:S==0?-1.12:S==6?-3.:-1.5));}
  float t=0.,d=1.,m=0.,near=9.; for(int i=0;i<150;i++){d=map(ro+rd*t);m=M;if(M<1.5||M>2.5)near=min(near,d);if(d<.0012||t>16.)break;t+=d;}
  vec2 v=gl_FragCoord.xy/R*2.-1.; float ed=(1.-v.x*v.x)*(1.-v.y*v.y); vec3 bg=S==6?vec3(0.):vec3(.0042,.0040,.0062)+ed*(vec3(.018,.008,.045)*exp(-2.*length(u))+vec3(.10,.03,.16)*exp(-7.*near)*(S==5?0.:.22)); vec3 c=bg;
  if(d<.01){vec3 p=ro+rd*t,n,r; c=shade(p,rd,m,n,r); float t2=.03,d2=1.; for(int i=0;i<44;i++){d2=map(p+n*.01+r*t2);if(d2<.003||t2>5.)break;t2+=d2;} 
    if(d2<.01){float m2=M;vec3 n2,r2;vec3 c2=shade(p+r*t2,r,m2,n2,r2); c=m>1.5&&m<2.5?bg*.5+c2*.42*exp(-t2*.6):mix(c,c2*(m>.5?vec3(1.,.6,.4):vec3(.9)),.6);} else if(m>1.5&&m<2.5)c=bg*.9; if(m>1.5&&m<2.5)c=mix(bg,c,smoothstep(0.,.3,gl_FragCoord.y/R.y));}
  col+=c;} col/=float(AA); col=col*(2.51*col+.03)/(col*(2.43*col+.59)+.14); gl_FragColor=vec4(pow(col,vec3(.4545)),1.);}
