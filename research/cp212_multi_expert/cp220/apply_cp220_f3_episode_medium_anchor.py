#!/usr/bin/env python3
"""Require the existing medium-horizon anchor for a profitable incumbent override."""
from pathlib import Path
import sys

path = Path(sys.argv[1]) / "native_replay/Cp220GrowthSelector.cs"
source = path.read_text()


def edit(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(f"Expected exactly one source anchor, found {source.count(old)}: {old}")
    source = source.replace(old, new)


edit(" readonly bool episodeScaleSupportEnabled=", """ readonly bool episodeMediumAnchorEnabled=Environment.GetEnvironmentVariable("RESEARCH_CP220_F3_EPISODE_MEDIUM_ANCHOR")=="1";
 readonly bool episodeScaleSupportEnabled=""")
edit("bool requireWalletMatch=true){", "bool requireWalletMatch=true,bool requireMediumAnchor=false){")
edit("  int mid=Anchor(28,20,7),slow=Anchor(84,60,9);", """  int mid=Anchor(28,20,7),slow=Anchor(84,60,9);
  if(requireMediumAnchor&&mid<0)return Array.Empty<Score>();""")
edit("  var birth=cohortBirth[selected];", """  var birth=cohortBirth[selected];
  if(episodeMediumAnchorEnabled
     &&Scores(cohorts[selected],at.Date,wallet,donors,requireMediumAnchor:true).Length!=2)
   return false;""")
edit("   int side=ScaleSide(Scores(book,at.Date,wallet,donors,requireWalletMatch:false),wallet);",
     """   int side=ScaleSide(Scores(book,at.Date,wallet,donors,requireWalletMatch:false,
                              requireMediumAnchor:episodeMediumAnchorEnabled),wallet);""")
edit("EpisodeScaleSupportEnabled=episodeScaleSupportEnabled,EpisodeGuardRejections=",
     "EpisodeScaleSupportEnabled=episodeScaleSupportEnabled,EpisodeMediumAnchorEnabled=episodeMediumAnchorEnabled,EpisodeGuardRejections=")
edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");', """  var newMarks=new Dictionary<string,Mark[]>{{"I",A(.001,.001).TakeLast(19).ToArray()},
                                             {"X",A(.002,.002).TakeLast(19).ToArray()}};
  T(Scores(newMarks,t,100,new[]{"I","X"}).Length==2,"fast history remains available to default selector");
  T(Scores(newMarks,t,100,new[]{"I","X"},requireMediumAnchor:true).Length==0,"younger fast-only override ineligible");
  newMarks["I"]=A(.001,.001);newMarks["X"]=A(.002,.002);
  T(Scores(newMarks,t,100,new[]{"I","X"},requireMediumAnchor:true).Length==2,"mature paired observations support an override");
  Console.WriteLine("CP220F PASS "+c+" fixtures");""")
path.write_text(source)
print("F3 episode medium-anchor requirement applied")
