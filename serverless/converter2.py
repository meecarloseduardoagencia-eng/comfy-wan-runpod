#!/usr/bin/env python3
"""Converte um template de UI do ComfyUI (com 1 subgrafo) para o formato API, de forma genérica.
Uso: converter2.py template.json object_info.json saida.json [nome=valor ...]
  nome = nome de uma entrada do subgrafo (ex.: prompt, text, value, width, noise_seed) ou 'imagem' (arquivo do LoadImage).
Também importável: converter(tmpl, oi, overrides) -> dict API. Criado em 03/12/2026 (H3 e LTX-2.5)."""
import json, sys

PRIM = {"INT", "FLOAT", "STRING", "BOOLEAN"}
PULAR = {"MarkdownNote", "Note", "Reroute"}

def _e_widget(spec):
    t = spec[0]
    return isinstance(t, list) or t in ("COMBO", "COMFY_DYNAMICCOMBO_V3") or (isinstance(t, str) and bool(set(t.split(",")) & PRIM))

def _ler(d, wv, i, r, prefixo=""):
    """Lê widgets na ordem das entradas; expande COMFY_DYNAMICCOMBO_V3 (sub-entradas viram 'combo.sub')."""
    for sec in ("required", "optional"):
        for nome, spec in (d.get(sec) or {}).items():
            if not spec or not _e_widget(spec): continue
            if i >= len(wv): return i
            opts = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
            v = wv[i]; i += 1; r[prefixo + nome] = v
            if opts.get("control_after_generate") and i < len(wv) and wv[i] in ("fixed", "randomize", "increment", "decrement"): i += 1
            if spec[0] == "COMFY_DYNAMICCOMBO_V3":
                op = [o for o in opts.get("options", []) if o.get("key") == v]
                if op: i = _ler(op[0].get("inputs") or {}, wv, i, r, prefixo + nome + ".")
    return i

def valores(oi, no):
    wv = no.get("widgets_values")
    if isinstance(wv, dict): return dict(wv)
    d = oi[no["type"]]["input"]; ordem = oi[no["type"]].get("input_order") or {}
    dd = {sec: {n: (d.get(sec) or {}).get(n) for n in (ordem.get(sec) or list((d.get(sec) or {}).keys()))} for sec in ("required", "optional")}
    r = {}; _ler(dd, list(wv or []), 0, r); return r

def converter(tmpl, oi, ov=None):
    ov = dict(ov or {})
    sg = tmpl["definitions"]["subgraphs"][0]
    inst = [n for n in tmpl["nodes"] if n["type"] == sg["id"]][0]
    top = {n["id"]: n for n in tmpl["nodes"] if n["type"] not in PULAR and n["id"] != inst["id"]}
    toplinks = {l[0]: l for l in tmpl["links"]}          # [id, origem, slot, destino, slot_dest, tipo]
    inner = {n["id"]: n for n in sg["nodes"]}
    innerlinks = {l["id"]: l for l in sg["links"]}
    # valores promovidos: widgets_values da instância seguem as entradas não-IMAGE/MASK do subgrafo
    ext = {}; wv = list(inst.get("widgets_values") or [])
    nomes_w = [i["name"] for i in sg["inputs"] if not set(str(i.get("type", "")).split(",")) & {"IMAGE", "MASK", "LATENT", "MODEL", "CLIP", "VAE", "CONDITIONING", "AUDIO", "VIDEO"}]
    for k, nm in enumerate(nomes_w): ext[nm] = wv[k] if k < len(wv) else None
    for k, v in ov.items():
        if k in ext and ext[k] is not None and not isinstance(ext[k], str) and isinstance(v, str):
            v = (v.lower() == "true") if isinstance(ext[k], bool) else type(ext[k])(v)
        ext[k] = v
    inst_in = {e["name"]: e.get("link") for e in inst.get("inputs", [])}
    api = {}

    def id_top(i): return f"t{i}"
    def id_in(i): return f"s{i}"

    def montar_top(nid):
        k = id_top(nid)
        if k in api: return
        no = top[nid]; ins = valores(oi, no) if no["type"] in oi else {}
        if no["type"] == "LoadImage" and "imagem" in ov: ins["image"] = ov["imagem"]
        api[k] = {"class_type": no["type"], "inputs": ins}
        for e in no.get("inputs", []):
            if e.get("link") is None: continue
            l = toplinks[e["link"]]; o = l[1]
            if o == inst["id"]:  # saída do subgrafo alimentando nó de cima
                ins[e["name"]] = saida_sub(l[2])
            else:
                montar_top(o); ins[e["name"]] = [id_top(o), l[2]]

    def saida_sub(slot):
        lk = [l for l in sg["links"] if l["target_id"] == -20 and l["target_slot"] == slot][0]
        montar_in(lk["origin_id"]); return [id_in(lk["origin_id"]), lk["origin_slot"]]

    def entrada_sub(slot):
        nm = sg["inputs"][slot]["name"]
        if inst_in.get(nm) is not None and nm not in ov:
            l = toplinks[inst_in[nm]]; montar_top(l[1]); return ("ref", [id_top(l[1]), l[2]])
        return ("val", ext.get(nm))

    def resolve(link_id):
        l = innerlinks[link_id]; o = l["origin_id"]
        if o == -10: return entrada_sub(l["origin_slot"])
        if inner[o]["type"] == "Reroute": return resolve(inner[o]["inputs"][0]["link"])
        montar_in(o); return ("ref", [id_in(o), l["origin_slot"]])

    def montar_in(nid):
        k = id_in(nid)
        if k in api: return
        no = inner[nid]; ins = valores(oi, no) if no["type"] in oi else {}
        api[k] = {"class_type": no["type"], "inputs": ins}
        for e in no.get("inputs", []):
            if e.get("link") is None: continue
            _, v = resolve(e["link"]); ins[e["name"]] = v

    for nid, no in top.items():
        if no["type"] in ("SaveVideo", "SaveImage", "VHS_VideoCombine"): montar_top(nid)
    # nós de saída internos (ex.: SaveVideo dentro do subgrafo)
    for nid, no in inner.items():
        if no["type"] in ("SaveVideo", "SaveImage"): montar_in(nid)
    if "prefixo" in ov:
        for v in api.values():
            if v["class_type"] in ("SaveVideo", "SaveImage"): v["inputs"]["filename_prefix"] = ov["prefixo"]
    return api

if __name__ == "__main__":
    tmpl = json.load(open(sys.argv[1])); oi = json.load(open(sys.argv[2]))
    ov = dict(a.split("=", 1) for a in sys.argv[4:] if "=" in a)
    api = converter(tmpl, oi, ov)
    json.dump(api, open(sys.argv[3], "w"), indent=1, ensure_ascii=False)
    print(len(api), "nos")
