"""Attach to an owned Chrome profile and run the standalone CLI conversation flow."""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen

ORIGIN = "https://chatgpt.com"


class BeforeSend(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def check_qualified_enrollment(enrollment):
    if enrollment.get("browser_profile") != "chrome":
        raise BeforeSend("browser_unavailable")


def browser_directory():
    return Path.home() / ".local/share/polyinference/chatgpt-search"


def _linux_chrome(directory):
    bundled = directory / "google-chrome/opt/google/chrome/google-chrome"
    executable = shutil.which("google-chrome-stable") or shutil.which("google-chrome")
    if executable is None and bundled.resolve() == bundled and bundled.is_file() and os.access(bundled, os.X_OK):
        executable = str(bundled)
    if executable is None:
        raise BeforeSend("browser_unavailable")
    profile = directory / "chrome"
    if profile.is_symlink():
        raise BeforeSend("browser_unavailable")
    return executable, profile


def _prepare_linux_chrome(directory):
    executable, profile = _linux_chrome(directory)
    print("Sign in to ChatGPT in the dedicated Chrome window, then choose Exit from Chrome's menu.",
          file=sys.stderr, flush=True)
    try:
        subprocess.run([executable, f"--user-data-dir={profile}", "--no-first-run",
                        "--no-default-browser-check", "--new-window", ORIGIN + "/"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise BeforeSend("browser_unavailable") from exc


def setup_browser(directory):
    """Prepare the persistent Chrome profile used by every later CDP run."""
    if directory != browser_directory():
        raise BeforeSend("invalid_enrollment_path")
    if not sys.platform.startswith("linux") or not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise BeforeSend("browser_unavailable")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if directory.resolve() != directory or directory.stat().st_mode & 0o077 or directory.stat().st_uid != os.getuid():
        raise ValueError("ChatGPT Search requires an owned private enrollment directory")
    _prepare_linux_chrome(directory)
    enrollment = {"version": 1, "mode": "browser", "browser_profile": "chrome", "identity": "browser-session"}
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
    try:
        with os.fdopen(os.open(directory / "enrollment.json", flags, 0o600), "w") as stream:
            json.dump(enrollment, stream)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        pass
    return True


def _loopback_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def _attached_page(playwright, directory, deadline):
    executable, profile = _linux_chrome(directory)
    port = _loopback_port()
    argv = [executable, f"--user-data-dir={profile}", f"--remote-debugging-port={port}",
            "--remote-debugging-address=127.0.0.1", "--headless=new", "--no-first-run",
            "--no-default-browser-check", ORIGIN + "/"]
    try:
        process = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        raise BeforeSend("browser_unavailable") from exc
    browser = None
    try:
        endpoint = f"http://127.0.0.1:{port}"
        while remaining := deadline.remaining():
            if process.poll() is not None:
                raise BeforeSend("browser_unavailable")
            try:
                with urlopen(endpoint + "/json/version", timeout=min(0.25, remaining)) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.05)
        else:
            raise BeforeSend("deadline")
        remaining = deadline.remaining()
        if not remaining:
            raise BeforeSend("deadline")
        browser = playwright.chromium.connect_over_cdp(endpoint, timeout=max(1, remaining * 1000))
        context = browser.contexts[0]
        page = next((item for item in context.pages if item.url.startswith(ORIGIN)), None) or context.new_page()
        page.set_default_timeout(max(1, deadline.remaining() * 1000))
        if not page.url.startswith(ORIGIN):
            page.goto(ORIGIN + "/", wait_until="domcontentloaded")
        yield page
    finally:
        if browser is not None:
            browser.close()
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


_RUN_CHAT = r"""async (args) => {
  const out = {ok:false, session_status:null, access_token_source:null, models_status:null, model:null,
    prepare_status:null, finalize_status:null, proof_token_present:false,
    chat_requirements_token_present:false, post_status:null, stream_event_count:0,
    after_detail_status:null, posted_user_found:false, assistant_tail_text:"", conversation_id:null, code:null};
  const requestDelayMs = Math.max(0, Number(args.requestDelayMs || 0));
  const stopAt = args.remainingMs === undefined ? Infinity : performance.now() + args.remainingMs;

  function b64Json(obj) { return btoa(unescape(encodeURIComponent(JSON.stringify(obj)))); }
  function fnvMurmurHex(st) {
    let t = 2166136261 >>> 0;
    for (let i = 0; i < st.length; i++) { t ^= st.charCodeAt(i); t = Math.imul(t, 16777619) >>> 0; }
    t ^= t >>> 16; t = Math.imul(t, 2246822507) >>> 0; t ^= t >>> 13;
    t = Math.imul(t, 3266489909) >>> 0; t ^= t >>> 16;
    return (t >>> 0).toString(16).padStart(8, "0");
  }
  function currentAssetUrl() {
    const script = Array.from(document.scripts).find((item) => item.src && item.src.includes("/cdn/assets/"));
    return script ? script.src : "https://chatgpt.com/";
  }
  async function pause(multiplier = 1) {
    if (requestDelayMs > 0) await new Promise((resolve) => setTimeout(resolve, requestDelayMs * multiplier));
  }
  async function fetchSessionWithBackoff() {
    let response = null;
    for (let attempt = 0; attempt < 3; attempt++) {
      await pause(attempt === 0 ? 1 : 2 * attempt);
      response = await fetch("/api/auth/session", {credentials:"include"});
      out.session_status = response.status;
      if (response.status !== 429) return response;
    }
    return response;
  }
  function sentinelConfig() {
    return [2880,new Date().toString(),4294705152,Math.random(),navigator.userAgent,currentAssetUrl(),null,
      navigator.language,navigator.languages.join(","),Math.random(),"userAgent−"+navigator.userAgent,
      "location","document",performance.now(),crypto.randomUUID(),"",navigator.hardwareConcurrency,
      Date.now()-100000,0,0,0,0,0,0,0];
  }
  function requirementsProbeToken() {
    const config=sentinelConfig(); config[3]=1; config[9]=1; return "gAAAAAC"+b64Json(config);
  }
  function solveProofOfWork(requirements) {
    const pow=requirements.proofofwork||{}; if (!pow.required) return null;
    const seed=pow.seed; const difficulty=String(pow.difficulty||""); const start=performance.now();
    const config=sentinelConfig();
    for (let i=0;i<500000;i++) { config[3]=i; config[9]=Math.round(performance.now()-start);
      const answer=b64Json(config);
      if (fnvMurmurHex(seed+answer).slice(0,difficulty.length)<=difficulty) return "gAAAAAB"+answer+"~S";
    }
    return null;
  }
  function fail(code) { out.code=code; return out; }

  const sessionResponse=await fetchSessionWithBackoff();
  if (!sessionResponse || !sessionResponse.ok) return fail("session_request_failed");
  const session=await sessionResponse.json();
  const accessToken=session.accessToken||session.access_token||"";
  out.access_token_source=accessToken?"session":null;
  if (!accessToken) return fail("no_access_token");
  const authHeaders={"authorization":"Bearer "+accessToken,"accept":"application/json, text/plain, */*",
    "content-type":"application/json"};

  await pause();
  const modelsResponse=await fetch("/backend-api/models",{credentials:"include",headers:authHeaders});
  out.models_status=modelsResponse.status;
  if (!modelsResponse.ok) return fail("models_request_failed");
  const models=await modelsResponse.json();
  const modelList=Array.isArray(models.models)?models.models:[];
  const available=modelList.filter((item)=>item&&item.slug).map((item)=>item.slug).sort();
  const model=models.default_model_slug||available[0]||null;
  out.model=model;
  if (!model) return fail("models_unavailable");

  await pause();
  const prepareResponse=await fetch("/backend-api/sentinel/chat-requirements/prepare",{
    method:"POST",credentials:"include",headers:authHeaders,body:JSON.stringify({p:requirementsProbeToken()})});
  out.prepare_status=prepareResponse.status;
  if (!prepareResponse.ok) return fail("prepare_request_failed");
  const prepared=await prepareResponse.json();
  const proofToken=solveProofOfWork(prepared); out.proof_token_present=Boolean(proofToken);
  const finalizeBody={prepare_token:prepared.prepare_token||""};
  if (proofToken) finalizeBody.proofofwork=proofToken;

  await pause();
  const finalizeResponse=await fetch("/backend-api/sentinel/chat-requirements/finalize",{
    method:"POST",credentials:"include",headers:authHeaders,body:JSON.stringify(finalizeBody)});
  out.finalize_status=finalizeResponse.status;
  if (!finalizeResponse.ok) return fail("finalize_request_failed");
  const finalized=await finalizeResponse.json();
  const chatRequirementsToken=finalized.token||"";
  out.chat_requirements_token_present=Boolean(chatRequirementsToken);

  const messageId=crypto.randomUUID();
  const payload={action:"next",messages:[{id:messageId,author:{role:"user"},
    content:{content_type:"text",parts:[args.message]},metadata:{}}],model:model,model_slug:model,
    requested_default_model:model,timezone_offset_min:args.timezoneOffsetMin,timezone:args.timezone,
    conversation_mode:{kind:"primary_assistant"},suggestions:[],history_and_training_disabled:false,
    force_paragen:false,force_rate_limit:false};
  const postHeaders={"authorization":"Bearer "+accessToken,"accept":"text/event-stream",
    "content-type":"application/json","OpenAI-Sentinel-Chat-Requirements-Token":chatRequirementsToken,
    "OpenAI-Sentinel-Proof-Token":proofToken||"","OAI-Telemetry":"[1,null]"};

  await pause();
  if (performance.now() >= stopAt || Date.now() >= (args.cutoffMs ?? Infinity)) return fail("deadline");
  const postResponse=await fetch("/backend-api/conversation",{
    method:"POST",credentials:"include",headers:postHeaders,body:JSON.stringify(payload)});
  out.post_status=postResponse.status;
  const streamText=await postResponse.text();
  out.stream_event_count=(streamText.match(/^data: /gm)||[]).length;
  if (!postResponse.ok) return fail("post_request_failed");
  for (const line of streamText.split(/\r?\n/)) {
    if (!line.startsWith("data: ")) continue;
    const eventText=line.slice(6).trim(); if (!eventText||eventText==="[DONE]") continue;
    try { const event=JSON.parse(eventText);
      if (!out.conversation_id&&typeof event.conversation_id==="string") out.conversation_id=event.conversation_id;
      if (!out.conversation_id&&event.conversation&&typeof event.conversation.id==="string")
        out.conversation_id=event.conversation.id;
    } catch (_) {}
  }
  if (!out.conversation_id) return fail("conversation_id_missing");

  await pause();
  const afterResponse=await fetch("/backend-api/conversation/"+encodeURIComponent(out.conversation_id),{
    credentials:"include",headers:authHeaders});
  out.after_detail_status=afterResponse.status;
  if (!afterResponse.ok) return fail("verification_request_failed");
  const after=await afterResponse.json();
  for (const node of Object.values(after.mapping||{})) {
    const message=node&&node.message; if (!message) continue;
    if (message.id===messageId) out.posted_user_found=true;
    if ((message.author||{}).role==="assistant") {
      const parts=((message.content||{}).parts||[]);
      const text=Array.isArray(parts)?parts.filter((part)=>typeof part==="string").join("\n").trim():"";
      if (text) out.assistant_tail_text=text;
    }
  }
  out.ok=postResponse.ok&&out.posted_user_found;
  return out;
}"""


class FixtureTurn:
    def __init__(self, fixture, message):
        self.fixture, self.message = fixture, message
        if fixture.get("before_send"):
            raise BeforeSend(fixture["before_send"])

    def submit_and_observe(self):
        if self.fixture.get("unresolved"):
            raise RuntimeError("Fixture lost its reply")
        return dict(self.fixture["result"])


class BrowserTurn:
    def __init__(self, page, message, deadline=None):
        self.page, self.message = page, message
        self.deadline = deadline

    def submit_and_observe(self):
        args = {"message": self.message, "timezone": "America/Toronto",
                "timezoneOffsetMin": 300, "requestDelayMs": 1500}
        if self.deadline is not None:
            args.update(remainingMs=self.deadline.remaining() * 1000,
                        cutoffMs=self.deadline.cutoff.timestamp() * 1000)
        return self.page.evaluate(_RUN_CHAT, args)


@contextmanager
def open_turn(ledger, message, deadline):
    if ledger.enrollment["mode"] == "fixture":
        yield FixtureTurn(json.loads(ledger.read_private("fixture.json")), message)
        return
    check_qualified_enrollment(ledger.enrollment)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise BeforeSend("browser_unavailable") from exc
    with sync_playwright() as playwright:
        with _attached_page(playwright, ledger.directory, deadline) as page:
            yield BrowserTurn(page, message, deadline)
