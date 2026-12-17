using System;
using System.IO;
using System.Globalization;
using System.Linq;
internal static class F3mReceiptParity {
 static DateTime Time(string s)=>DateTime.Parse(s,CultureInfo.InvariantCulture,DateTimeStyles.RoundtripKind);
 internal static void Run(string[] args){
  if(args.Length!=5)throw new ArgumentException("usage: --f3m-a3-receipt birth cutoff events.tsv output.tsv");
  var birth=Time(args[1]);var end=Time(args[2]);
  var book=new F3mShadowBook("archived-reference",birth,100);
  foreach(var line in File.ReadLines(args[3])){
   var v=line.Split('\t');if(v.Length!=5)throw new Exception("A3B_EVENT_SCHEMA");
   book.Ingest(Time(v[0]),v[1],int.Parse(v[2],CultureInfo.InvariantCulture),v[3],double.Parse(v[4],CultureInfo.InvariantCulture));
  }
  book.Advance(end);
  var prior=book.Prior(end).OrderBy(x=>x.At).ThenBy(x=>x.Mode,StringComparer.Ordinal);
  long rows=0;
  using(var o=new StreamWriter(args[4])){
   foreach(var p in prior){
    o.WriteLine(string.Join("\t",p.At.ToString("yyyy-MM-ddTHH:mm:ssZ",CultureInfo.InvariantCulture),p.Mode,p.Normal.ToString("R",CultureInfo.InvariantCulture),p.Stress.ToString("R",CultureInfo.InvariantCulture)));rows++;
   }
  }
  Console.WriteLine($"A3B_RECEIPT_TRANSPORT events={book.Events} paired_marks={rows} cutoff={end:O} archived receipts only");
 }
}
