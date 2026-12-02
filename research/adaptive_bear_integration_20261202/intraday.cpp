#include <iostream>
#include <fstream>
#include <string>
#include <charconv>
#include <chrono>
#include <iomanip>
#include <algorithm>
#include <stdexcept>
#include <cmath>
using namespace std;using namespace std::chrono;
struct Bar{long t=-1;double o=0,h=0,l=0,c=0;int n=0;};
int digits(const string& s,int i,int n){int v=0;for(int j=0;j<n;j++)v=10*v+s[i+j]-'0';return v;}
void emit(ostream& f,Bar& b,int tf){if(b.n)f<<b.t+tf<<','<<b.o<<','<<b.h<<','<<b.l<<','<<b.c<<','<<b.n<<'\n';}
void add(ostream& f,Bar& b,long t,double *v,int tf){long k=t/tf*tf;if(b.t!=k){emit(f,b,tf);b={k,v[0],v[1],v[2],v[3],1};}else{b.h=max(b.h,v[1]);b.l=min(b.l,v[2]);b.c=v[3];b.n++;}}
int main(int argc,char**argv){if(argc!=3)return 2;ifstream f(argv[1]);if(!f)throw runtime_error("missing");ofstream h1(string(argv[2])+"_H1.csv"),h4(string(argv[2])+"_H4.csv");h1<<"available_min,open,high,low,close,count\n"<<setprecision(17);h4<<"available_min,open,high,low,close,count\n"<<setprecision(17);string s,key="";getline(f,s);long day=0,last=-1,n=0;Bar b1,b4;while(getline(f,s)){if(s.compare(0,10,key)!=0){key=s.substr(0,10);day=sys_days(year{digits(s,0,4)}/month{unsigned(digits(s,5,2))}/std::chrono::day{unsigned(digits(s,8,2))}).time_since_epoch().count();}long t=day*1440+digits(s,11,2)*60+digits(s,14,2);if(t<=last)throw runtime_error("nonmonotonic");last=t;double v[4];size_t pos=s.find(',')+1;for(int k=0;k<4;k++){auto r=from_chars(s.data()+pos,s.data()+s.size(),v[k]);if(r.ec!=errc()||!isfinite(v[k])||v[k]<=0)throw runtime_error("price");pos=r.ptr-s.data()+1;}add(h1,b1,t,v,60);add(h4,b4,t,v,240);n++;}emit(h1,b1,60);emit(h4,b4,240);cerr<<argv[2]<<" M1 rows="<<n<<'\n';}
