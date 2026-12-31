"""No model calls. Exercise browser proof and V39 batch merging."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import batch31
import common36
import current_kline
import hover39
import pipeline36
import probe28
import recall37
import severity38
import state38
from common import read
from test_impact38 import record


def state(h=400, lost=0, outside=0):
    return dict(width=800,height=h,pageHeight=h+300,bars=40,dates=5,
                lostDates=lost,outside=outside)


def sample(*changes):
    return dict(zip(("idle","before","entry","move","exit"),
                    [state(),state(),*changes]))


class Rules(unittest.TestCase):
    def test_growth_independent_of_missing_ticks(self):
        for base in (dict(state(), dates=0), dict(state(), bars=0), state(outside=4)):
            self.assertFalse(hover39.clip_baseline_ready(base))
            trace=sample(state(800),state(1600),state(3200))
            trace["before"]=base
            self.assertEqual(hover39.classify(trace),"hover_canvas_growth")

    def test_only_repeated_growth(self):
        self.assertEqual(hover39.classify(sample(state(800),state(1600),state(3200))),
                         "hover_canvas_growth")
        for states in (sample(state(800),state(800),state(400)),
                       sample(state(420),state(425),state()),
                       sample(state(800),dict(state(1600),pageHeight=700),state())):
            self.assertNotEqual(hover39.classify(states),"hover_canvas_growth")

    def test_clip_requires_both_signals_and_exit(self):
        bad = state(lost=3,outside=25)
        self.assertEqual(hover39.classify(sample(bad,bad,bad)), "hover_plot_clipped")
        for states in (sample(bad,bad,state()),sample(bad,bad),sample(bad,state(),bad),
                       sample(*[state(lost=4)]*3),sample(*[state(outside=20)]*3)):
            self.assertNotEqual(hover39.classify(states),"hover_plot_clipped")

    def test_unverified_preserves_scores(self):
        normal = record()
        res = severity38.complete(normal,dict(verified=False),dict(verified=False,status="unverified"))
        self.assertEqual(res["issues"],[])
        self.assertEqual(res["checks"]["hover39"]["status"],"unverified")

    def test_stream_and_mixed_tags(self):
        previous=record("usability")
        previous["items"]["usability"]["expert"]["severity"]="mild"
        alert=dict(verified=True,status="hover_canvas_growth",receipt="proof",
                   frames=["before.jpg","entry.jpg","move.jpg"],
                   states=sample(state(800),state(1600),state(3200)))
        with (tempfile.TemporaryDirectory() as tmp,
              patch.multiple(batch31,G=Path(tmp),render=lambda *a:"one",
                prepare=lambda *a,**kw:["one",{"common36":{}},None,None,{}]),
              patch.object(batch31,"spec",lambda *a:None),
              patch.object(probe28,"package",return_value=(None,None)),
              patch.object(common36,"protect",return_value=set()),
              patch.object(common36,"drag_trace",return_value={}),
              patch.object(state38,"collect") as reset,
              patch.object(hover39,"collect",return_value=alert) as guard,
              patch.object(pipeline36,"judge",return_value=previous),
              patch.object(recall37,"after_review",side_effect=lambda r,*a:r)):
            for run,client in [("offline",None),("scored",Mock())]:
                (_,path,ts,err),=current_kline.stream([("one","query")],client=client,
                            run=run,hover39=True,browser_slots=1)
                self.assertIsNone(err)
                self.assertEqual(ts["hover39_status"],"hover_canvas_growth")
                if client is None:
                    self.assertIsNone(path)
                else:
                    self.assertIn("hover39-",str(path))
                    result=read(path)
                    self.assertEqual(result["labels"]["usability"],0)
                    self.assertEqual(result["severities"],["mild","severe"])
                    self.assertEqual(result["issues"][-1]["kind"],alert["status"])
                    self.assertNotIn("keep",result)
            self.assertEqual(guard.call_count,2)
            reset.assert_not_called()

    def test_overrides_model_pass_without_new_item(self):
        bad=state(lost=3,outside=25)
        trace=dict(verified=True,status="hover_plot_clipped",states=sample(bad,bad,bad),
                   frames=["before.jpg","entry.jpg","move.jpg","exit.jpg"],receipt="hash")
        final=severity38.complete(record(),dict(verified=False),trace)
        self.assertEqual(len(final["labels"]),8)
        self.assertEqual(sum(final["labels"].values()),7)
        self.assertEqual(final["items"]["usability"]["severities"],["severe"])
        self.assertEqual(min(final["groups"].values()),0)


class Browser(unittest.TestCase):
    def test_redraw_only_on_retina(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws=Path(tmp)
            (ws/"index.html").write_text("""<!doctype html>
            <canvas id="kline" style="width:800px;height:400px"></canvas>
            <script>
            window.__probe = () => ({ application: true });
            const c = document.querySelector("canvas"), d = devicePixelRatio;
            c.width=800*d; c.height=400*d;
            function draw(h){
              const g=c.getContext('2d');g.setTransform(d,0,0,d,0,0);
              g.clearRect(0,0,800,h);
              for(let i=0;i<20;i++){
                g.fillRect(30+i*35,h*.75,9,15);
                if(i%4===0)g.fillText("12-"+(i+1),30+i*35,h-10);
              }
            }
            draw(400);c.onpointermove=()=>draw(c.height);
            </script>""")
            res=hover39.collect(ws,"index.html",ws/"proof")
            self.assertEqual(res["status"],"hover_plot_clipped")
            self.assertTrue(res["clipBaselineReady"])
            self.assertEqual(len(res["frames"]),4)
            self.assertTrue(all((ws/"proof"/p).is_file() for p in res["frames"]))

