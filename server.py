"""AI 个人学习导师 —— 本地网页服务（仅标准库）。"""

from __future__ import annotations

import copy
import gzip
import hashlib
import json
import mimetypes
import os
import shutil
import sys
import time
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from queue import Queue
from threading import Thread
from urllib.parse import urlparse

from app import attachments, brief as brief_mod
from app import classify, hotness, llm, mastery, memory, plan, profile, router, salience, skills_fetch, tutors
from paths import data_dir, open_browser, resource_path

WEB = str(resource_path("web"))
ACCESS_CODE = os.environ.get("ACCESS_CODE", "").strip()
RATE: dict[str, deque] = {}
RATE_LOCK = None
RATE_LIMIT = 60  # 每分钟每 IP

import threading  # noqa: E402

RATE_LOCK = threading.Lock()


def _tutor_options() -> list[dict]:
    """给主导师简报用的自定义导师清单（只给 id / 名字 / 领域，不给它的全部关键词）。"""
    return [{"id": t["id"], "name": t["name"], "domain": t["domain"]} for t in tutors.list_tutors()]


def _bootstrap_resource_data() -> None:
    """首次运行：把打包进只读资源的种子/题库/分类表复制到可写 data/（已存在则不覆盖）。"""
    data = data_dir()
    for rel in ("data/seed/experiences.txt", "data/seed/questionnaire.json", "data/taxonomy.json"):
        src = resource_path(rel)
        if not src.exists():
            continue
        dst = data / rel[len("data/"):]
        if dst.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)


def _ensure_ssl_certs() -> None:
    """打包后 OpenSSL 默认 CA 路径可能失效（如 MSYS2 构建）→ 用随包 CA bundle 兜底。"""
    if os.environ.get("SSL_CERT_FILE"):
        return
    try:
        import ssl
        if ssl.create_default_context().cert_store_stats().get("x509_ca", 0) > 0:
            return
    except Exception:  # noqa: BLE001
        pass
    for cand in (
        os.path.join(str(resource_path("certs")), "ca-bundle.pem"),
        os.path.join(os.path.dirname(sys.executable), "certs", "ca-bundle.pem"),
    ):
        if os.path.isfile(cand):
            os.environ["SSL_CERT_FILE"] = cand
            return


_ASK_CACHE: "OrderedDict[str, dict]" = OrderedDict()
_ASK_CACHE_MAX = 32
_ZERO_USAGE = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cache_hit_tokens": 0, "cache_miss_tokens": 0}


def _ask_cache_key(
    question: str, consent: bool, profile_obj: dict, options: list[dict], att_sig: str = ""
) -> str:
    raw = json.dumps(
        [question.strip(), bool(consent), profile_obj, [o["id"] for o in options], att_sig],
        ensure_ascii=False, sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _att_sig(data: dict) -> str:
    """有附件时给缓存 key 加一个指纹，避免「同问题不同图」误命中。"""
    if not (data.get("images") or data.get("files")):
        return ""
    raw = json.dumps(
        [data.get("images") or [], data.get("files") or [], bool(data.get("rich_layout"))],
        ensure_ascii=False, sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _cache_get(key: str) -> dict | None:
    if key not in _ASK_CACHE:
        return None
    _ASK_CACHE.move_to_end(key)
    return copy.deepcopy(_ASK_CACHE[key])


def _cache_put(key: str, payload: dict) -> None:
    _ASK_CACHE[key] = copy.deepcopy(payload)
    _ASK_CACHE.move_to_end(key)
    while len(_ASK_CACHE) > _ASK_CACHE_MAX:
        _ASK_CACHE.popitem(last=False)


def _cached_payload(payload: dict) -> dict:
    """同一问题 + 同一同意状态再问：不调模型、不重复入库。"""
    cached = copy.deepcopy(payload)
    cached["cached"] = True
    cached["usage"] = dict(_ZERO_USAGE)
    cached["entry"] = None
    cached["replan"] = None
    if cached.get("salience"):
        cached["salience"] = {**cached["salience"], "reason": "命中缓存（同一问题 + 同一同意状态），未重复入库"}
    return cached


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WEB, **kwargs)

    def _json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        if length > 32 * 1024 * 1024:
            raise ValueError("请求体太大（上限约 32MB）；请减少附件或换小一点的文件")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _user_key(self):
        return (self.headers.get("X-LLM-Key") or "").strip() or None

    def _allow(self) -> bool:
        if ACCESS_CODE and self.headers.get("X-Access-Code", "") != ACCESS_CODE:
            self._json({"error": "需要访问码", "code": "ACCESS_CODE"}, 401)
            return False
        ip = self.client_address[0]
        now = time.time()
        with RATE_LOCK:
            bucket = RATE.setdefault(ip, deque())
            while bucket and now - bucket[0] > 60:
                bucket.popleft()
            if len(bucket) >= RATE_LIMIT:
                self._json({"error": "请求过于频繁，请稍后再试", "code": "RATE_LIMIT"}, 429)
                return False
            bucket.append(now)
        return True

    def _sse(self, event, payload):
        merged = {"type": event}
        if isinstance(payload, dict):
            merged.update(payload)
        body = f"event: {event}\ndata: {json.dumps(merged, ensure_ascii=False)}\n\n".encode("utf-8")
        self.wfile.write(body)
        self.wfile.flush()

    def _ask_stream(self, data):
        q = (data.get("question") or "").strip()
        if not q:
            return self._json({"error": "问题不能为空"}, 400)
        key = self._user_key()
        try:
            att = attachments.prepare(
                data.get("images") or [], data.get("files") or [], api_key=key,
                rich=bool(data.get("rich_layout")), mock=not llm.live_ready(key),
            )
        except (ValueError, RuntimeError) as exc:
            return self._json({"error": str(exc)}, 400)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            q_class = classify.classify(q, hotness.tag_counts(), api_key=key)
            q_sal = salience.decide(q, q_class["tags"], "qa")
            if (att["images"] or att["files"]) and q_sal["tier"] == "skip":
                q_sal = {**q_sal, "tier": "minor", "reason": "随附了材料，按次要层入库"}
            if q_sal["tier"] == "skip":
                self._sse(
                    "done",
                    {
                        "roles": [],
                        "classification": q_class,
                        "salience": q_sal,
                        "brief": None,
                        "context": [],
                        "answers": {},
                        "summary": "这条信息过短或属于寒暄，没有下发给下级，也没有入库。",
                        "entry": None,
                        "usage": {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0},
                    },
                )
                return

            self._sse("stage", {"text": "正在生成简报"})
            p = profile.load_profile() or {}
            options = _tutor_options()
            cache_key = _ask_cache_key(q, bool(data.get("consent_sensitive")), p, options, _att_sig(data))
            cached = _cache_get(cache_key)
            if cached:
                self._sse("done", _cached_payload(cached))
                return
            ctx = router.context_for(q, bool(data.get("consent_sensitive")), q_class["tags"], limit=4)
            before = llm.usage_snapshot()
            names = {t["id"]: t["name"] for t in options}
            brief = brief_mod.build(
                q, p, ctx, api_key=key, tutor_options=options,
                attachments=att["parts"], extra_text=att["extra_text"],
            )
            brief["role_names"] = names
            self._sse("brief", brief)

            roles = brief["roles"] or router.route(q) or ["subject"]
            box: Queue = Queue()

            def work(role: str) -> None:
                try:
                    role_ctx = router.context_for_role(role, ctx)
                    if role in router.ROLE_ORDER:
                        system, user = router.role_prompt(
                            role, q, brief["summary"], brief["tasks"].get(role, ""), role_ctx,
                            extra_text=att["extra_text"],
                        )
                        full = ""
                        try:
                            for delta in llm.chat_stream(
                                system, user, max_tokens=2200, api_key=key, attachments=att["parts"]
                            ):
                                if delta:
                                    full += delta
                                    box.put(("delta", role, delta))
                        except Exception:  # noqa: BLE001 - 流中途失败：有正文就收下，没正文回退非流式
                            if not full:
                                full = llm.chat(system, user, max_tokens=2200, api_key=key, attachments=att["parts"])
                                box.put(("delta", role, full))
                        if not full.strip():
                            full = llm.chat(system, user, max_tokens=2200, api_key=key, attachments=att["parts"])
                            box.put(("delta", role, full))
                        text = tutors.absorb_role_answer(role, q, full)
                    else:
                        system, user = tutors.tutor_prompt(
                            role, q, brief["summary"], brief["tasks"].get(role, ""), role_ctx
                        )
                        if att["extra_text"]:
                            user += att["extra_text"]
                        full = ""
                        try:
                            for delta in llm.chat_stream(
                                system, user, temperature=0.5, max_tokens=2200, api_key=key, attachments=att["parts"]
                            ):
                                if delta:
                                    full += delta
                                    box.put(("delta", role, delta))
                        except Exception:  # noqa: BLE001
                            if not full:
                                full = llm.chat(
                                    system, user, temperature=0.5, max_tokens=2200, api_key=key, attachments=att["parts"]
                                )
                                box.put(("delta", role, full))
                        if not full.strip():
                            full = llm.chat(
                                system, user, temperature=0.5, max_tokens=2200, api_key=key, attachments=att["parts"]
                            )
                            box.put(("delta", role, full))
                        text = tutors.finish_tutor_answer(role, q, full)["answer"]
                    box.put(("role", role, text))
                except Exception as exc:  # noqa: BLE001
                    box.put(("role_error", role, str(exc)))

            threads = [Thread(target=work, args=(role,), daemon=True) for role in roles]
            for thread in threads:
                thread.start()

            answers = {}
            completed = 0
            while completed < len(roles):
                kind, role, payload = box.get()
                if kind == "delta":
                    answers[role] = answers.get(role, "") + payload
                    self._sse("role_delta", {"role": role, "text": payload})
                elif kind == "role":
                    answers[role] = payload
                    self._sse("role", {"role": role, "text": payload})
                    completed += 1
                else:
                    self._sse("role_error", {"role": role, "message": payload})
                    completed += 1

            c = q_class
            s = q_sal
            entry = None
            if s["tier"] != "skip":
                entry = memory.add(
                    "qa", c["category"], c["tags"] or router.tags_for(q, roles), "normal", q, tier=s["tier"]
                )
            plan_update = self._auto_replan(p, key)
            if plan_update:
                self._sse("replan", {"plan": plan_update})
            done_payload = {
                "roles": roles,
                "classification": c,
                "salience": s,
                "context": ctx,
                "answers": answers,
                "summary": router.aggregate(answers, names) if answers else "",
                "role_names": names,
                "entry": entry,
                "replan": plan_update,
                "attachments": {"images": att["images"], "files": att["files"]},
                "usage": llm.usage_delta(before),
            }
            _cache_put(cache_key, done_payload)
            self._sse("done", done_payload)
        except Exception as exc:  # noqa: BLE001
            try:
                self._sse("error", {"message": str(exc)})
            except Exception:  # noqa: BLE001
                pass

    def _auto_replan(self, p, key):
        """每 REPLAN_EVERY 条新提问重排一次；失败不影响主回答。"""
        if not p or not plan.question_replan_due():
            return None
        try:
            signals = plan.recent_questions(6)
            text = plan.replan_from_questions(p, signals, plan.load_plan(), api_key=key)
            meta = plan.save_plan(
                text, reason=f"按最近 {len(signals)} 条提问重排", qa_seen=plan.qa_count()
            )
            return {"text": text, **meta}
        except Exception as exc:  # noqa: BLE001
            return {"error": str(exc)}

    def _tutor_ask_stream(self, data):
        """导师页的逐 token 流式提问：delta 事件 + done 事件（含关键词与记忆更新）。"""
        tutor_id = str(data.get("id") or "")
        question = (data.get("question") or "").strip()
        if not question:
            return self._json({"error": "问题不能为空"}, 400)
        key = self._user_key()
        try:
            system, user = tutors.tutor_prompt(tutor_id, question)
            att = attachments.prepare(
                data.get("images") or [], data.get("files") or [], api_key=key,
                rich=bool(data.get("rich_layout")), mock=not llm.live_ready(key),
            )
        except (ValueError, RuntimeError) as exc:
            return self._json({"error": str(exc)}, 400)
        if att["extra_text"]:
            user += att["extra_text"]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            before = llm.usage_snapshot()
            full = ""
            for delta in llm.chat_stream(
                system, user, temperature=0.5, max_tokens=2200, api_key=key, attachments=att["parts"]
            ):
                if delta:
                    full += delta
                    self._sse("delta", {"text": delta})
            if not full.strip():
                full = llm.chat(
                    system, user, temperature=0.5, max_tokens=2200, api_key=key, attachments=att["parts"]
                )
                self._sse("delta", {"text": full})
            result = tutors.finish_tutor_answer(tutor_id, question, full)
            result["usage"] = llm.usage_delta(before)
            result["attachments"] = {"images": att["images"], "files": att["files"]}
            self._sse("done", result)
        except Exception as exc:  # noqa: BLE001
            try:
                self._sse("error", {"message": str(exc)})
            except Exception:  # noqa: BLE001
                pass

    def _send_static_gzip(self) -> bool:
        """静态文本资源（html/js/css）在客户端支持时 gzip 压缩后再发。"""
        if "gzip" not in (self.headers.get("Accept-Encoding") or ""):
            return False
        rel = urlparse(self.path).path.lstrip("/") or "index.html"
        if not rel.endswith((".html", ".js", ".css", ".svg")):
            return False
        full = os.path.normpath(os.path.join(WEB, rel))
        if not full.startswith(os.path.normpath(WEB) + os.sep) or not os.path.isfile(full):
            return False
        with open(full, "rb") as fh:
            data = fh.read()
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype == "application/javascript":
            ctype += "; charset=utf-8"
        body = gzip.compress(data, compresslevel=6)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)
        return True

    def do_GET(self):
        if not self.path.startswith("/api/") and self._send_static_gzip():
            return None
        path = urlparse(self.path).path
        if path.startswith("/api/") and not self._allow():
            return None
        if path == "/api/privacy/entries":
            return self._json({"entries": memory.all_entries()})
        if path == "/api/privacy/export":
            body = json.dumps(memory.export_all(), ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="experiences-export.json"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return None
        if path == "/api/memory":
            return self._json(
                {
                    "groups": memory.grouped(),
                    "names": classify.names(),
                    "hot": hotness.tag_counts(),
                }
            )
        if path == "/api/tutors":
            return self._json(
                {
                    "tutors": tutors.list_tutors(),
                    "skills": tutors.list_skills(),
                    "personas": tutors.list_personas(),
                    "roles": [
                        {**tutors.role_memory_public(role), "name": router.ROLE_NAMES[role]}
                        for role in tutors.ROLE_IDS
                    ],
                }
            )
        if path == "/api/state":
            meta = plan.load_meta()
            key = self._user_key()
            return self._json(
                {
                    "questions": profile.load_questionnaire(),
                    "profile": profile.load_profile(),
                    "plan": {"text": plan.load_plan() or "", **meta},
                    "mastery": mastery.stats(),
                    "checkins": len(mastery.recent_checkins()),
                    "entries": len(memory.all_entries()),
                    "mock": not llm.live_ready(key),
                    "model": llm.model_name(),
                    "caps": attachments.capabilities(key),
                }
            )
        return super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            if path.startswith("/api/") and not self._allow():
                return None
            data = self._read()
            if path == "/api/ask_stream":
                return self._ask_stream(data)
            if path == "/api/profile":
                p = profile.build_profile(data.get("answers", {}))
                profile.save_profile(p)
                return self._json({"profile": p})
            if path == "/api/plan":
                p = profile.load_profile()
                if not p:
                    return self._json({"error": "请先完成问卷"}, 400)
                text = plan.make_plan(p, api_key=self._user_key())
                meta = plan.save_plan(text, reason="按画像初次生成")
                return self._json({"plan": {"text": text, **meta}})
            if path == "/api/ask":
                q = (data.get("question") or "").strip()
                if not q:
                    return self._json({"error": "问题不能为空"}, 400)
                key = self._user_key()
                try:
                    att = attachments.prepare(
                        data.get("images") or [], data.get("files") or [], api_key=key,
                        rich=bool(data.get("rich_layout")), mock=not llm.live_ready(key),
                    )
                except (ValueError, RuntimeError) as exc:
                    return self._json({"error": str(exc)}, 400)
                q_class = classify.classify(q, hotness.tag_counts(), api_key=key)
                q_sal = salience.decide(q, q_class["tags"], "qa")
                if (att["images"] or att["files"]) and q_sal["tier"] == "skip":
                    q_sal = {**q_sal, "tier": "minor", "reason": "随附了材料，按次要层入库"}
                if q_sal["tier"] == "skip":
                    return self._json(
                        {
                            "roles": [],
                            "classification": q_class,
                            "salience": q_sal,
                            "brief": None,
                            "context": [],
                            "answers": {},
                            "summary": "这条信息过短或属于寒暄，没有下发给下级，也没有入库。",
                            "entry": None,
                            "usage": {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0},
                        }
                    )
                p = profile.load_profile() or {}
                options = _tutor_options()
                cache_key = _ask_cache_key(q, bool(data.get("consent_sensitive")), p, options, _att_sig(data))
                cached = _cache_get(cache_key)
                if cached:
                    return self._json(_cached_payload(cached))
                ctx = router.context_for(q, bool(data.get("consent_sensitive")), q_class["tags"], limit=4)
                before = llm.usage_snapshot()
                names = {t["id"]: t["name"] for t in options}
                brief = brief_mod.build(
                    q, p, ctx, api_key=key, tutor_options=options,
                    attachments=att["parts"], extra_text=att["extra_text"],
                )
                brief["role_names"] = names
                roles = brief["roles"] or router.route(q) or ["subject"]

                def answer(role: str):
                    role_ctx = router.context_for_role(role, ctx)
                    if role in router.ROLE_ORDER:
                        return role, router.ask_role(
                            role, q, brief["summary"], brief["tasks"].get(role, ""), role_ctx,
                            api_key=key, attachments=att["parts"], extra_text=att["extra_text"],
                        )
                    return role, tutors.ask_tutor(
                        role, q, api_key=key, brief=brief["summary"],
                        task=brief["tasks"].get(role, ""), context=role_ctx,
                        attachments=att["parts"], extra_text=att["extra_text"],
                    )

                with ThreadPoolExecutor(max_workers=max(1, len(roles))) as pool:
                    pairs = list(pool.map(answer, roles))
                answers = {}
                for role, result in pairs:
                    if isinstance(result, dict):
                        answers[role] = result["answer"]
                    else:
                        answers[role] = tutors.absorb_role_answer(role, q, result)
                c = q_class
                s = q_sal
                entry = None
                if s["tier"] != "skip":
                    entry = memory.add(
                        "qa", c["category"], c["tags"] or router.tags_for(q, roles), "normal", q, tier=s["tier"]
                    )
                plan_update = self._auto_replan(p, key)
                payload = {
                    "roles": roles,
                    "classification": c,
                    "salience": s,
                    "brief": brief,
                    "context": ctx,
                    "answers": answers,
                    "summary": router.aggregate(answers, names),
                    "role_names": names,
                    "entry": entry,
                    "replan": plan_update,
                    "attachments": {"images": att["images"], "files": att["files"]},
                    "usage": llm.usage_delta(before),
                }
                _cache_put(cache_key, payload)
                return self._json(payload)
            if path == "/api/extract":
                key = self._user_key()
                name = str(data.get("name") or "文档")[:120]
                try:
                    out = attachments.extract_for_note(
                        name, data.get("data") or "", api_key=key, mock=not llm.live_ready(key)
                    )
                except (ValueError, RuntimeError) as exc:
                    return self._json({"error": str(exc)}, 400)
                return self._json(out)
            if path == "/api/note":
                text = (data.get("text") or "").strip()
                if len(text) < 4:
                    return self._json({"error": "请至少写 4 个字"}, 400)
                key = self._user_key()
                c = classify.classify(text, hotness.tag_counts(), api_key=key)
                tags = (data.get("tags") or c["tags"] or ["补充"])[:6]
                sensitivity = (data.get("sensitivity") or "normal").strip()
                if sensitivity not in {"public", "normal", "sensitive"}:
                    return self._json({"error": "sensitivity 取值不合法"}, 400)
                s = salience.decide(text, tags, "self")
                if s["tier"] == "skip":
                    return self._json(
                        {
                            "skipped": True,
                            "classification": c,
                            "salience": s,
                            "profile": profile.load_profile(),
                            "profile_changes": [],
                        }
                    )
                entry = memory.add("self", c["category"], tags, sensitivity, text, tier=s["tier"])
                p = profile.load_profile()
                update = {"profile": p, "changes": [], "reason": "还没有画像，先做问卷"}
                plan_update = None
                if p:
                    want_replan = bool(data.get("replan", True)) and bool(plan.load_plan())
                    if want_replan:
                        try:
                            # 一次调用同时拿回「画像更新 + 计划变化」，省掉原来的第二次模型调用
                            update = profile.update_with_plan(
                                p, text, plan.recent_signals(8), plan.load_plan() or "", api_key=key
                            )
                            plan_change = (update.get("plan_change") or "").strip()
                            if plan_change:
                                plan_update = {
                                    "text": plan_change,
                                    **plan.save_plan(
                                        plan_change, reason="信息录入后重排（画像+计划一次调用）", qa_seen=plan.qa_count()
                                    ),
                                }
                        except Exception as exc:  # noqa: BLE001
                            plan_update = {"error": str(exc)}
                    else:
                        update = profile.update_from_text(p, text, api_key=key)
                return self._json(
                    {
                        "entry": entry,
                        "classification": c,
                        "salience": s,
                        "profile": update.get("profile"),
                        "profile_changes": update.get("changes", []),
                        "profile_reason": update.get("reason", ""),
                        "replanned": bool(plan_update and "text" in plan_update),
                        "plan": plan_update,
                    }
                )
            if path == "/api/tutors":
                try:
                    tutor = tutors.create_tutor(
                        data.get("name") or "",
                        data.get("domain") or "",
                        data.get("skill") or "study-coach",
                        data.get("prompt") or "",
                        data.get("persona") or "default",
                    )
                except ValueError as exc:
                    return self._json({"error": str(exc)}, 400)
                return self._json({"tutor": tutor})
            if path == "/api/tutors/delete":
                if not tutors.delete_tutor(str(data.get("id") or "")):
                    return self._json({"error": "导师不存在"}, 404)
                return self._json({"deleted": True})
            if path == "/api/tutors/update":
                try:
                    tutor = tutors.update_tutor(str(data.get("id") or ""), str(data.get("persona") or ""))
                except ValueError as exc:
                    return self._json({"error": str(exc)}, 400)
                if not tutor:
                    return self._json({"error": "导师不存在"}, 404)
                return self._json({"tutor": tutor})
            if path == "/api/skills/fetch":
                try:
                    skill = skills_fetch.fetch_skill(str(data.get("url") or ""))
                except ValueError as exc:
                    return self._json({"error": str(exc)}, 400)
                return self._json({"skill": skill})
            if path == "/api/tutor_ask_stream":
                return self._tutor_ask_stream(data)
            if path == "/api/tutor_ask":
                question = (data.get("question") or "").strip()
                if not question:
                    return self._json({"error": "问题不能为空"}, 400)
                key = self._user_key()
                try:
                    att = attachments.prepare(
                        data.get("images") or [], data.get("files") or [], api_key=key,
                        rich=bool(data.get("rich_layout")), mock=not llm.live_ready(key),
                    )
                    result = tutors.ask_tutor(
                        str(data.get("id") or ""), question, api_key=key,
                        attachments=att["parts"], extra_text=att["extra_text"],
                    )
                except (ValueError, RuntimeError) as exc:
                    return self._json({"error": str(exc)}, 400)
                result["attachments"] = {"images": att["images"], "files": att["files"]}
                return self._json(result)
            if path == "/api/checkin":
                subject = data.get("subject") or "其他"
                minutes = int(data.get("minutes") or 0)
                rating = data.get("rating") or "半懂"
                note = (data.get("note") or "").strip()
                text = f"学习 {subject} {minutes} 分钟（{rating}）" + (f"：{note}" if note else "")
                key = self._user_key()
                c = classify.classify(text + " " + note, hotness.tag_counts(), api_key=key)
                tags = sorted({subject, *c["tags"]})
                s = salience.decide(text + " " + note, tags, "review")
                tier = s["tier"] if s["tier"] != "skip" else "minor"
                entry = memory.add("review", c["category"] if c["tags"] else "subject", tags, "normal", text, tier=tier)
                result = {
                    "entry": entry,
                    "classification": c,
                    "salience": {**s, "tier": tier},
                    "mastery": mastery.stats(),
                    "replanned": False,
                }
                p = profile.load_profile()
                if p:
                    try:
                        new_text = plan.replan(p, mastery.recent_checkins(), plan.load_plan(), api_key=key)
                        meta = plan.save_plan(new_text, reason=f"打卡复盘：{subject} {minutes} 分钟（{rating}）")
                        result["plan"] = {"text": new_text, **meta}
                        result["replanned"] = True
                    except Exception as exc:  # noqa: BLE001
                        result["plan_error"] = str(exc)
                return self._json(result)
            if path == "/api/privacy/update":
                entry = memory.update(int(data.get("id") or 0), data)
                if not entry:
                    return self._json({"error": "条目不存在"}, 404)
                return self._json({"entry": entry})
            if path == "/api/privacy/delete":
                memory.delete(int(data.get("id") or 0))
                return self._json({"deleted": True})
            return self._json({"error": "not found"}, 404)
        except Exception as exc:  # noqa: BLE001
            return self._json({"error": str(exc)}, 500)

    def log_message(self, fmt, *args):
        pass

    def do_DELETE(self):
        if not self._allow():
            return None
        if urlparse(self.path).path == "/api/profile":
            profile.clear_profile()
            return self._json({"cleared": True})
        return self._json({"error": "not found"}, 404)


def main() -> None:
    llm.load_env()
    _ensure_ssl_certs()
    _bootstrap_resource_data()
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"serving on http://127.0.0.1:{port}  (model={llm.model_name()}, mock={not llm.live_ready()})")
    # 双击打包后的 exe 时自动开浏览器；源码运行想自动打开可设 AI_TUTOR_OPEN_BROWSER=1
    if getattr(sys, "frozen", False) or os.environ.get("AI_TUTOR_OPEN_BROWSER") == "1":
        open_browser(f"http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
