"""Send study snapshots to the configured SoSci parent frame."""

import base64
import json
import os
from urllib.parse import urlsplit


def bridge_html(context, messages, completed, feedback=None, visualization=None):
    """Build trusted bridge HTML with all dynamic data encoded as base64."""
    origin = os.environ.get("TEACHCL_SOSCI_ORIGIN", "https://survey.ifkw.lmu.de")
    parsed = urlsplit(origin)
    if (parsed.scheme != "https" or not parsed.netloc or parsed.username or
            parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise ValueError("TEACHCL_SOSCI_ORIGIN must be an HTTPS origin.")
    origin = origin.rstrip("/")
    snapshot = {
        "v": 1,
        "session_run_id": context.session_run_id,
        "study_phase": context.study_phase,
        "participant_code": context.participant_code,
        "scenario_id": context.scenario_id,
        "arm_code": context.arm_code,
        "messages": [
            {"role": m["role"], "content": m["content"]}
            for m in messages if m.get("role") in ("user", "assistant")
        ],
        "final": bool(completed),
    }
    if completed:
        snapshot["feedback"] = feedback
        snapshot["visualization"] = visualization
    data = base64.b64encode(json.dumps(
        {"origin": origin, "snapshot": snapshot}, ensure_ascii=False
    ).encode("utf-8")).decode("ascii")
    return """<script>
(() => {
  const raw = atob('""" + data + """');
  const bytes = Uint8Array.from(raw, c => c.charCodeAt(0));
  const {origin, snapshot} = JSON.parse(new TextDecoder().decode(bytes));
  const survey = window.parent.parent;
  if (survey === window.parent) return;
  window.addEventListener('message', event => {
    const data = event.data;
    if (event.origin !== origin || event.source !== survey || !data ||
        data.type !== 'n3.chat.init' || data.v !== 1 ||
        data.session_run_id !== snapshot.session_run_id ||
        data.study_phase !== snapshot.study_phase ||
        data.participant_code !== snapshot.participant_code ||
        data.scenario_id !== snapshot.scenario_id ||
        String(data.arm_code) !== snapshot.arm_code ||
        typeof data.nonce !== 'string') return;
    survey.postMessage({...snapshot, type: 'n3.chat.snapshot', nonce: data.nonce}, origin);
  });
  survey.postMessage({type: 'n3.chat.ready', v: 1}, origin);
})();
</script>"""
