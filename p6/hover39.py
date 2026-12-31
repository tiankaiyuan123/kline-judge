"""DPR 2 browser-only check. Report repeated destructive redraws without a model call."""
from pathlib import Path
import re

from playwright.sync_api import Error as BrowserError

from common import digest, read
from target26 import capture
from safe import cleaned

DATE = re.compile(r"(?:\d{2,4}[-./年])?\d{1,2}[-./月]\d{1,2}日?")


def measure(rect, geometry):
    """Count plotted columns and date ticks relative to the plot, not the viewport."""
    x, y, w, h = (rect[k] for k in ("x", "y", "width", "height"))
    bars, outside, ticks, lost = set(), set(), set(), set()
    for layer in geometry:
        if layer.get("dom"):
            continue
        l, t, r, b = layer["bounds"]
        if abs(x-l) > .20*w or abs(y-t) > .2*h or r-l < .6*w or b-t < .50*h:
            continue
        for a, u, c, v, *_ in layer.get("bars", []):
            mid = (a+c)/2
            if not x <= mid <= x+w or not .25 <= abs(c-a) <= .10*w:
                continue
            # Keep volume and price marks separate, even on the same date.
            key = (round(mid-x), round((u+v)/2-y))
            bars.add(key)
            if min(u,v) > y+1.02*h or max(u,v) < y-.02*h:
                outside.add(key)
        for _, u, _, v, label in layer.get("text", []):
            if DATE.fullmatch(str(label).strip()):
                ticks.add(str(label))
                if min(u,v) > y+1.04*h:
                    lost.add(str(label))
    return dict(width=round(w), height=round(h), bars=len(bars), outside=len(outside),
                dates=len(ticks), lostDates=len(lost))


def clip_baseline_ready(base):
    """True only when the resting plot provides a usable clipping comparison."""
    return (base["bars"] >= 10 and base["dates"] >= 2 and not base["lostDates"]
            and base["outside"] <= .05*base["bars"])


def classify(states):
    """Return one high-confidence defect or an explicit coverage state."""
    if not all(k in states for k in ("idle", "before", "entry", "move")):
        return "unverified"
    idle, base, first, second = (states[k] for k in ("idle", "before", "entry", "move"))
    if any(abs(idle[k]-base[k]) > 3 for k in ("height","width")):
        return "unverified"
    if any(abs(s["width"]-base["width"]) > .10*base["width"] for s in (first,second)):
        return "unverified"
    h0, h1, h2 = [s["height"] for s in (base,first,second)]
    if h0 >= 130 and h1 >= 1.6*h0 and h2 >= 1.6*h1 and h2-h0 >= 480:
        if second["pageHeight"]-base["pageHeight"] >= .60*(h2-h0):
            return "hover_canvas_growth"
    if "exit" not in states:
        return "unverified"

    def clipped(s):
        return (abs(s["height"]-h0) <= .08*h0
                and s["bars"] >= .60*base["bars"]
                and s["outside"] >= max(5, .35*s["bars"])
                and s["lostDates"] >= max(2, .5*base["dates"]))

    if (clip_baseline_ready(base) and clipped(first) and clipped(second) and clipped(states["exit"])):
        return "hover_plot_clipped"
    if max(h1,h2) > 1.4*h0 or clipped(first) or clipped(second):
        return "unverified"
    return "no_trigger"


def run_probe(page, frame, plot, out, desc):
    trace = desc["hover39"] = dict(pixelRatio=frame.evaluate("devicePixelRatio"), states={},
                                   status="unverified", frames=[])
    states = trace["states"]
    if trace["pixelRatio"] != 2:
        trace["reason"] = "wrong_device_scale"
        return
    page.mouse.move(1, 1)
    plot.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
    page.wait_for_timeout(230)

    def sample(key):
        box = plot.bounding_box(timeout=1600)
        if not box or box["height"] < 110 or box["width"] < 200:
            raise ValueError("plot not visible")
        geometry = frame.evaluate("window.__judgeHoverGeometry39()")
        if not isinstance(geometry, list) or not all(isinstance(z,dict) for z in geometry):
            raise ValueError("unexpected plot geometry")
        geometry, skipped = cleaned(geometry)
        state = measure(box,geometry)
        state["invalidPrimitives"] = skipped
        state["pageHeight"] = frame.evaluate("document.documentElement.scrollHeight")
        state["top"] = round(box["y"])
        states[key] = state
        if key != "idle":
            name = key+".jpg"
            page.screenshot(path=out/name, quality=87, scale="css", timeout=4200)
            trace["frames"].append(name)
        return box

    sample("idle")
    page.wait_for_timeout(180)
    box = sample("before")
    l, r = max(3,box["x"]), min(1276,box["x"]+box["width"])
    top, bottom = max(4,box["y"]), min(896,box["y"]+box["height"])
    if r-l < 150 or bottom-top < 80 or (l <= 3 and top <= 4):
        trace["reason"] = "plot_not_reachable"
        return
    for key, frac in (("entry",.34),("move",.76)):
        point = [round(l+(r-l)*frac),round(top+(bottom-top)*.41)]
        hit = plot.evaluate("""(el,p)=>{const t=document.elementFromPoint(...p);
        return !!t && (t===el || el.contains(t) || t.contains(el) ||
        (t.parentElement===el.parentElement && ['canvas','svg','div'].includes(t.localName)))}""",point)
        if not hit:
            trace["reason"] = "pointer_blocked"
            return
        page.mouse.move(*point)
        page.wait_for_timeout(260)
        box = sample(key)
        states[key]["pointer"] = point
        if box["height"] > 4096:
            trace["reason"] = "growth_safety_limit"
            break
    # Never send another move if the next doubled backing store could be excessive.
    if box["height"] <= 2100:
        page.mouse.move(1,1)
        page.wait_for_timeout(300)
        sample("exit")
    trace["status"] = classify(states)


def collect(ws, name, out):
    out = Path(out)
    def probe(page,frame,plot,snap,desc):
        run_probe(page,frame,plot,out,desc)
    try:
        capture(ws, name, out, local_probe=probe, pixel_ratio=2)
    except (BrowserError, ValueError) as exc:
        return dict(status="unverified", verified=False, reason=type(exc).__name__, pixelRatio=2,
                    clipBaselineReady=False)
    return summarize_receipt(out)


def summarize_receipt(out):
    file = out/"receipt.json"
    receipt = read(file)
    trace = receipt["hover39"]
    base = trace["states"].get("before")
    trace["clipBaselineReady"] = bool(base and clip_baseline_ready(base))
    if receipt["errors"] or receipt["blocked"]:
        trace.update(status="unverified", reason="browser_error_or_blocked_resource")
    trace["verified"] = trace["status"] in ("hover_canvas_growth","hover_plot_clipped")
    trace["receipt"] = digest(file.read_bytes())
    return trace


def finding(trace):
    if not trace["verified"]:
        return None
    states = trace["states"]
    kind = trace["status"]
    if kind == "hover_canvas_growth":
        heights = " → ".join(str(states[k]["height"]) for k in ("before","entry","move"))
        reason = f"双倍像素密度下仅移动鼠标，画布高度从 {heights} 像素连续增大，页面被撑长。"
    elif kind == "hover_plot_clipped":
        s = states["move"]
        reason = (f"双倍像素密度下悬停后 {s['outside']}/{s['bars']} 个柱形绘制到图外，"
                  f"{s['lostDates']} 个日期越界，移开后仍未恢复。")
    else:
        raise ValueError("invalid hover39 finding")
    return dict(item="usability",kind=kind,severity="severe",source="hover39",
                reason=reason,evidence=trace["frames"])

