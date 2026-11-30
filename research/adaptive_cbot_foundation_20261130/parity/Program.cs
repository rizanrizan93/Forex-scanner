using System.Globalization;
using Rizan.Adaptive;
CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
if(args.Length==0){var b=new ShadowBook();var s=new SeedSignal(100,9,1,.001,1.1,0);if(!b.TryOpen(s,6000,1.101,1.10101))throw new Exception("OPEN");b.Mark(6000,1.09,1.09001);if(b.Pending!=1)throw new Exception("SAME_TIME");b.Mark(6001,1.09,1.09001);if(b.Pending!=0||b.ClosedTotal!=1||b.Expectancy>=0)throw new Exception("STOP");Console.WriteLine("SHADOW_SELFTEST_PASS");return;}
var m=new Module9();var sweep=new M10Sweep(args.Length>2&&args[2]=="XAU");var slow=args.Length>2&&int.TryParse(args[2],out var mod)?new SlowLiquidity(mod):null;using var input=new StreamReader(args[0]);using var output=new StreamWriter(args[1]);input.ReadLine();
long start=new DateTimeOffset(2012,1,1,0,0,0,TimeSpan.Zero).ToUnixTimeSeconds()/60;
long stop=new DateTimeOffset(2019,1,1,0,0,0,TimeSpan.Zero).ToUnixTimeSeconds()/60;
Minute Parse(string s){var f=s.Split(',');return new(DateTimeOffset.Parse(f[0],CultureInfo.InvariantCulture).ToUnixTimeSeconds()/60,double.Parse(f[1]),double.Parse(f[2]),double.Parse(f[3]),double.Parse(f[4]));}
string? line=input.ReadLine();if(line==null)return;Minute prev=Parse(line);long n=0,signals=0;
output.WriteLine("minute,module,side,atr,anchor,h4");
while((line=input.ReadLine())!=null){var cur=Parse(line);if(cur.At>=stop)break;var s=slow!=null?slow.PushClosed(prev,cur.At):args.Length>2?sweep.PushClosed(prev,cur.At):m.PushClosed(prev,cur.At);n++;if(s is SeedSignal q&&q.At>=start){output.WriteLine($"{q.At},{q.Module},{q.Side},{q.Atr:R},{q.Anchor:R},{q.H4Strength:R}");signals++;}prev=cur;}
Console.WriteLine($"RAW_M1_ROWS={n} MODULE9_SIGNALS={signals}");
