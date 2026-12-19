record struct Row(DateTime At,double Open,double High,double Low,double Close,double Spread,int Roll,bool BuyOk,bool SellOk);
record SignalPoint(object Signal,double Fast=0,double Slow=0);

static partial class ResearchShadowRouter {
    internal sealed record Candidate(DateTime At,string Origin,int Side,double Atr,double Sl,double Tp,int Hold);
}
