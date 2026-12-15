#!/usr/bin/env python3
"""Convert a flat (no-subgraph) ComfyUI UI-format workflow into API format using the live server's /object_info.
Importable: convert(workflow_dict, object_info) -> api dict."""
import json, sys, urllib.request
SKIP = {"MarkdownNote", "Note"}
PRIMS = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO", "COLOR", "LOAD_3D"}
def is_widget(spec):
    t = spec[0]
    return isinstance(t, list) or t in PRIMS or t == "COMFY_DYNAMICCOMBO_V3"
def convert(wf, oi, drop_types=()):
    links = {l[0]: l for l in wf["links"]}
    nodes = {n["id"]: n for n in wf["nodes"] if n["type"] not in SKIP and n.get("mode", 0) == 0 and n["type"] not in drop_types}
    api = {}
    for nid, n in nodes.items():
        info = oi[n["type"]]; spec = {}
        for sec in ("required", "optional"): spec.update(info["input"].get(sec, {}))
        linked = {i["name"]: i["link"] for i in n.get("inputs", []) if i.get("link") is not None}
        wv = list(n.get("widgets_values") or []); inputs = {}; wi = 0
        for name, s in spec.items():
            w = is_widget(s)
            if w:
                val = wv[wi] if wi < len(wv) else None; wi += 1
                opts = s[1] if len(s) > 1 and isinstance(s[1], dict) else {}
                if opts.get("control_after_generate") or (name in ("seed", "noise_seed") and wi < len(wv) and wv[wi] in ("fixed", "randomize", "increment", "decrement")):
                    wi += 1
                if s[0] == "COMFY_DYNAMICCOMBO_V3":  # sub-widgets follow the selector
                    opt = next((o for o in opts.get("options", []) if o["key"] == val), None)
                    inputs[name] = val
                    if opt:
                        for sec in ("required", "optional"):
                            for sub in opt["inputs"].get(sec, {}):
                                if wi < len(wv): inputs[f"{name}.{sub}"] = wv[wi]; wi += 1
                    if name in linked: pass
                    continue
            if name in linked:
                l = links[linked[name]]
                if l[1] in nodes: inputs[name] = [str(l[1]), l[2]]
            elif w and val is not None:
                inputs[name] = val
        api[str(nid)] = {"class_type": n["type"], "inputs": inputs}
    return api
if __name__ == "__main__":
    oi = json.load(urllib.request.urlopen("http://127.0.0.1:8188/object_info"))
    print(json.dumps(convert(json.load(open(sys.argv[1])), oi), indent=1))
