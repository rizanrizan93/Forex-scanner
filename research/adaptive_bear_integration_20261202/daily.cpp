#include <iostream>
#include <fstream>
#include <string>
#include <charconv>
#include <chrono>
#include <iomanip>
#include <map>
#include <stdexcept>
#include <cmath>
using namespace std;using namespace std::chrono;
struct Bar{double open=0,high=0,low=0,close=0;int count=0;};
int digits(const string& s,int i,int n){int v=0;for(int j=0;j<n;j++){if(s[i+j]<'0'||s[i+j]>'9')throw runtime_error("date");v=10*v+s[i+j]-'0';}return v;}
int main(int argc,char**argv){if(argc!=5)return 2;bool london=string(argv[3])=="london";map<long,Bar> ds;long last=-9999999999L;long n=0,skipped=0;for(int file=1;file<=2;file++){
ifstream f(argv[file]);if(!f)throw runtime_error("missing");string s,key="";getline(f,s);long d=0,start=0,end=0;while(getline(f,s)){if(s.size()<20)throw runtime_error("short");if(s.compare(0,10,key)!=0){key=s.substr(0,10);year y{digits(s,0,4)};sys_days dd=y/month{unsigned(digits(s,5,2))}/day{unsigned(digits(s,8,2))};d=dd.time_since_epoch().count();start=sys_days(y/March/Sunday[std::chrono::last]).time_since_epoch().count();end=sys_days(y/October/Sunday[std::chrono::last]).time_since_epoch().count();}int hour=digits(s,11,2),minute=digits(s,14,2);bool dst=london&&file==1&&((d>start&&d<end)||(d==start&&hour>=2)||(d==end&&hour<1));long t=d*1440+hour*60+minute-(dst?60:0);if(t<=last){if(file==2){skipped++;continue;}throw runtime_error("non-monotonic");}last=t;long utc=t/1440;size_t pos=s.find(',')+1;double v[4];for(int k=0;k<4;k++){auto result=from_chars(s.data()+pos,s.data()+s.size(),v[k]);if(result.ec!=errc()||!isfinite(v[k])||v[k]<=0)throw runtime_error("bad price");pos=result.ptr-s.data()+1;}auto &b=ds[utc];if(!b.count){b.open=v[0];b.high=v[1];b.low=v[2];}b.high=max(b.high,v[1]);b.low=min(b.low,v[2]);b.close=v[3];b.count++;n++;}}
ofstream out(argv[4]);out<<"day,open,high,low,close,count\n"<<setprecision(17);int valid=0;for(auto &[d,b]:ds){out<<d<<','<<b.open<<','<<b.high<<','<<b.low<<','<<b.close<<','<<b.count<<'\n';if(b.count>=600)valid++;}cerr<<"rows="<<n<<" days="<<ds.size()<<" >=600="<<valid<<" overlap="<<skipped<<"\n";}
