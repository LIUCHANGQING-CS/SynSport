"""API integration check with an isolated database and separate accounts."""
import base64
import csv
import hashlib
import io
import zipfile
import wave
from openpyxl import load_workbook
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import subprocess
import stat
import time

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as folder:
    os.environ["SURVEY_DB"] = str(Path(folder) / "test.sqlite3")
    from backend.app import Project, Research, app, db, initialize_database

    initialize_database()
    from backend.security import password_hash

    with db() as connection:
        for user in ("researcher_a", "researcher_b"):
            connection.execute("INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                               (user, password_hash("test-only-password")))
    first = TestClient(app, base_url="https://testserver")
    other = TestClient(app, base_url="https://testserver")
    public = TestClient(app, base_url="https://testserver")

    def start(response_path, payload, invitation=None):
        credentials = {field: payload[field] for field in ("consent", "consent_version", "submission")}
        if invitation:
            credentials["invitation"] = invitation
        return public.post(response_path.removesuffix("/responses") + "/start", json=credentials)

    headers = {"X-SynSport-Request": "1", "Origin": "https://testserver"}
    os.environ.update(SYNSPORT_APP_ORIGIN="https://testserver", SYNSPORT_SESSION_SECRET="t" * 64,
                      SYNSPORT_TURNSTILE_SITE_KEY="site", SYNSPORT_TURNSTILE_SECRET_KEY="secret",
                      SYNSPORT_TURNSTILE_HOSTNAME="testserver")
    with db() as writer:
        writer.execute("BEGIN IMMEDIATE")
        assert public.get("/api/health").json() == {"ok": True}
    assert public.get("/api/admin/surveys").status_code == 401
    assert public.get("/api/admin/workspace").status_code == 401
    for client, username in ((first, "researcher_a"), (other, "researcher_b")):
        with patch("backend.accounts.auth_portal.provider_post", return_value={
            "success": True, "hostname": "testserver", "action": "research_auth",
        }):
            assert client.post("/api/auth/login", headers=headers, json={
                "username": username, "password": "test-only-password", "challenge": "challenge-" + username,
            }).status_code == 200
    data = {key: "Documented test field" for key, field in Project.model_fields.items()
            if field.is_required()}
    data["sample_size"] = 12
    data["discipline"] = "Human–computer interaction"
    pid = first.post("/api/admin/projects", json=data, headers=headers).json()["id"]
    assert other.get("/api/admin/projects").json() == []
    assert other.get(f"/api/admin/projects/{pid}").status_code == 404
    assert first.get(f"/api/admin/projects/{pid}").json()["metadata"]["sample_size"] == 12
    assert first.get("/api/admin/workspace").json()["projects"][0]["target"] == 12
    assert first.get("/api/auth/me").json()["account_code"] == "SS0001"
    profile = {"display_name": "Researcher A", "affiliation": "Test institution", "bio": "Test bio"}
    assert first.put("/api/account/profile", headers=headers, json=profile).json() == profile
    assert first.get("/api/admin/workspace").json()["profile"]["personal"] == profile
    assert other.get("/api/admin/workspace").json()["profile"]["personal"]["display_name"] == ""
    assert first.put("/api/account/profile", headers=headers, json=profile | {"role": "admin"}).status_code == 422
    assert any(event["event"] == "profile_updated" for event in first.get("/api/account/audit").json())
    assert not any(event["event"] == "profile_updated" for event in other.get("/api/account/audit").json())
    assert public.get("/api/account/audit").status_code == 401


    work = "/api/admin/working-drafts/new-survey"
    empty_work = {"base_revision": 0, "draft": {"instrument_type": "survey", "title": "",
        "research": {}, "experience": {}, "questions": [{"title": "", "options": ["", ""]}]},
        "step": "questions", "question": 0, "file_ids": ["1" * 32]}
    assert public.get(work).status_code == 401
    assert first.get(work).json() is None
    assert first.put(work, json=empty_work | {"question": 1}, headers=headers).status_code == 422
    malformed = empty_work["draft"] | {"questions": [None]}
    assert first.put(work, json=empty_work | {"draft": malformed}, headers=headers).status_code == 422
    drafts_directory = "/api/admin/working-drafts"
    assert public.get(drafts_directory).status_code == 401
    assert other.get(drafts_directory).json() == []
    named_slots = [("new-survey-" + "a" * 32, "survey", "First survey"),
                   ("new-survey-" + "b" * 32, "survey", "Second survey"),
                   ("new-quiz-" + "c" * 32, "quiz", "First quiz")]
    for slot, kind, title in named_slots:
        named = empty_work | {"draft": empty_work["draft"] | {"instrument_type": kind, "title": title}}
        assert first.put(f"{drafts_directory}/{slot}", json=named, headers=headers).status_code == 200
    assert {row["slot"]: row["title"] for row in first.get(drafts_directory).json()} == {
        slot: title for slot, _, title in named_slots}
    assert other.get(drafts_directory).json() == []
    committed_work = first.put(work, json=empty_work, headers=headers)
    assert committed_work.status_code == 200
    revision = committed_work.json()["revision"]
    assert first.get(work).json()["draft"] == empty_work["draft"]
    assert other.get(work).json() is None
    assert first.put(work, json=empty_work, headers=headers).status_code == 409
    staged = work + "/files/" + "1" * 32
    pdf_draft = b"%PDF-1.4\nStaged attachment"
    assert first.put(staged + "?filename=question.pdf", content=pdf_draft, headers=headers).status_code == 200
    assert first.get(staged).content == pdf_draft
    assert first.get(staged).headers["X-Draft-Content-Type"] == "application/pdf"
    invalid_snapshot = empty_work | {"draft": empty_work["draft"] | {"instrument_type": {}}}
    assert first.put(work, json=invalid_snapshot, headers=headers).status_code == 422
    receipt = headers | {"X-SynPoll-Working-Revision": str(revision), "X-SynPoll-Working-Slot": "new-survey"}
    retry_payload = {"slug": "retry-original", "title": "Idempotent draft", "questions": [{"title": "An item", "kind": "text"}]}
    created_once = first.post("/api/admin/surveys", json=retry_payload, headers=receipt)
    assert created_once.status_code == 201
    retried = first.post("/api/admin/surveys", json=retry_payload | {"slug": "retry-duplicate"}, headers=receipt)
    assert retried.json() == created_once.json()
    assert first.get("/api/admin/surveys/retry-duplicate").status_code == 404
    assert first.delete("/api/admin/surveys/retry-original", headers=headers).status_code == 200
    staged_id = "1" * 32
    staged_submission = retry_payload | {"slug": "atomic-material", "questions": [{
        "title": "Review the attached material", "kind": "text", "materials": [{"id": staged_id}],
        "content_blocks": [{"kind": "file", "material_id": staged_id, "label": ""}]
    }]}
    invalid_submission = staged_submission | {"questions": staged_submission["questions"] * 2}
    invalid_submission["questions"][0] = invalid_submission["questions"][0] | {"variable": "duplicate"}
    invalid_submission["questions"][1] = invalid_submission["questions"][1] | {"variable": "duplicate"}
    assert first.post("/api/admin/surveys", json=invalid_submission, headers=receipt).status_code == 422
    assert first.get("/api/admin/surveys/atomic-material").status_code == 404
    applied = first.post("/api/admin/surveys", json=staged_submission, headers=receipt)
    assert applied.status_code == 201, applied.text
    attached = f"/api/admin/projects/{applied.json()['project_id']}/materials/{staged_id}"
    assert first.get(attached).content == pdf_draft
    assert first.delete("/api/admin/surveys/atomic-material", headers=headers).status_code == 200
    assert other.get(staged).status_code == 404
    assert first.get(work).json()["files"] == ["1" * 32]
    stale_headers = headers | {"X-SynPoll-Working-Revision": "0", "X-SynPoll-Working-Slot": "new-survey"}
    stale_survey = {"slug": "stale-autosave", "title": "Stale survey", "questions": [
        {"title": "Would this be overwritten?", "kind": "text"}]}
    assert first.post("/api/admin/surveys", json=stale_survey, headers=stale_headers).status_code == 409
    assert first.get("/api/admin/surveys/stale-autosave").status_code == 404
    assert first.delete(work, params={"revision": 0}, headers=headers).status_code == 200
    assert first.get(work).json()["revision"] == revision
    assert first.delete(work, params={"revision": revision}, headers=headers).status_code == 200
    assert first.get(staged).status_code == 404
    assert other.get("/api/auth/me").json()["account_code"] == "SS0002"
    assert other.get("/api/admin/workspace").json()["projects"] == []
    research = dict.fromkeys(Research.model_fields, "Documented test field")
    research["ethics_status"] = "pending"
    upload = f"/api/admin/projects/{pid}/materials"
    pdf = b"%PDF-1.7\nTest material"
    assert other.post(upload, params={"filename": "study.pdf"}, content=pdf, headers=headers).status_code == 404
    assert first.post(upload, params={"filename": "bad.pdf"}, content=b"not PDF", headers=headers).status_code == 415
    material = first.post(upload, params={"filename": "study.pdf"}, content=pdf, headers=headers)
    assert material.status_code == 201, material.text
    attachment = material.json()
    assert first.get(upload + "/" + attachment["id"]).content == pdf
    assert other.get(upload + "/" + attachment["id"]).status_code == 404
    standalone = {"slug": "quick-questionnaire", "title": "Quick questionnaire", "questions": [
        {"title": "Is this clear?", "options": ["Yes", "No"]}
    ]}
    quick = first.post("/api/admin/surveys", json=standalone, headers=headers)
    assert quick.status_code == 201, quick.text
    quick_id = quick.json()["project_id"]
    quick_route = "/api/admin/surveys/quick-questionnaire"
    assert first.get(quick_route).json()["project_id"] == quick_id
    assert other.get(quick_route).status_code == 404
    assert any(project["id"] == quick_id and project["standalone"] for project in first.get("/api/admin/workspace").json()["projects"])
    partial = standalone | {"project_id": quick_id, "description": "A short introduction",
                            "research": {"ethics_status": "approved", "institution": "Test institution"}}
    assert first.put(quick_route, json=partial, headers=headers).status_code == 200
    assert first.patch(quick_route, json={"status": "ready"}, headers=headers).status_code == 200
    assert first.patch(quick_route, json={"status": "open"}, headers=headers).status_code == 409
    sound = io.BytesIO()
    with wave.open(sound, "wb") as recording:
        recording.setparams((1, 1, 8000, 0, "NONE", "not compressed"))
        recording.writeframes(bytes([128]) * 800)
    audio = first.post(upload, params={"filename": "prompt.wav"}, content=sound.getvalue(), headers=headers)
    assert audio.status_code == 201 and audio.json()["kind"] == "audio"
    assert first.post(upload, params={"filename": "invalid.wav"}, content=pdf, headers=headers).status_code == 415
    audio_attachment = audio.json()
    audio_url = "/api/surveys/study/materials/" + audio_attachment["id"]
    assert public.get(audio_url).status_code == 404
    material_url = "/api/surveys/study/materials/" + attachment["id"]
    image = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a+p0AAAAASUVORK5CYII=")
    background_upload = first.post(upload, params={"filename": "background.png"}, content=image, headers=headers)
    assert background_upload.status_code == 201
    bg_id = background_upload.json()["id"]
    background = {"kind": "image", "material_id": bg_id}
    background_url = "/api/surveys/study/materials/" + bg_id
    assert public.get(background_url).status_code == 404
    canvas = [
        {"kind": "text", "text": "Review the materials.",
         "placement": {"x": 8, "y": 6, "width": 40, "height": 16}},
        {"kind": "file", "material_id": audio_attachment["id"], "label": "Audio instruction"},
        {"kind": "code", "language": "HTML", "text": "  <script>display()</script>\n"},
        {"kind": "link", "url": "https://example.org/reference", "label": "Reference"},
        {"kind": "file", "material_id": attachment["id"], "label": "Prototype PDF"},
    ]
    payload = {"slug": "study", "title": "Study", "description": "Study notice",
               "project_id": pid, "research": research,
               "experience": {"theme": "forest", "feedback": "You may take a break.", "feedback_every": 2,
                              "font": "humanist", "appearance": {"palette": "custom", "accent": "#174fae",
                                "surface": "#ffffff", "ink": "#14243c", "heading_font": "classic"}},
               "questions": [{"title": "How clear was the prototype?", "options": ["Clear", "Unclear"], "materials": [attachment, audio_attachment], "content_blocks": canvas, "background": background}]}
    off_canvas = canvas[0] | {"placement": {"x": 90, "y": 0, "width": 40, "height": 25}}
    for blocks in ([*canvas, {"kind": "link", "url": "javascript:alert(1)"}], canvas[:-1], [off_canvas, *canvas[1:]]):
        invalid_canvas = payload | {"questions": [payload["questions"][0] | {"content_blocks": blocks}]}
        assert first.post("/api/admin/surveys", json=invalid_canvas, headers=headers).status_code == 422
    for invalid_background in ({"kind": "color", "color": "url(https://example.org)"},
                               {"kind": "preset", "palette": "unknown"},
                               {"kind": "image", "material_id": attachment["id"]}):
        invalid = payload | {"questions": [payload["questions"][0] | {"background": invalid_background}]}
        assert first.post("/api/admin/surveys", json=invalid, headers=headers).status_code == 422
    assert first.post("/api/admin/surveys", json=payload).status_code == 403
    assert other.post("/api/admin/surveys", json=payload, headers=headers).status_code == 404
    assert first.post("/api/admin/surveys", json=payload, headers=headers).status_code == 201
    route = "/api/admin/surveys/study"
    assert other.get(route + "/results").status_code == 404

    def transition(status):
        return first.patch(route, json={"status": status}, headers=headers)

    assert public.get("/api/studies").json() == []
    assert public.get(material_url).status_code == 404
    assert transition("open").status_code == 409
    assert transition("ready").status_code == 200
    assert transition("open").status_code == 409
    research["ethics_status"] = "approved"
    assert first.put(route, json=payload, headers=headers).status_code == 200
    assert transition("ready").status_code == 200
    assert transition("open").status_code == 200
    assert first.put(route, json=payload, headers=headers).status_code == 409
    assert first.delete(route, headers=headers).status_code == 409
    survey = public.get("/api/surveys/study").json()
    catalog = public.get("/api/studies").json()
    assert len(catalog) == 1 and catalog[0]["id"] == pid and catalog[0]["discipline"] == data["discipline"]
    detail = public.get(f"/api/studies/{pid}").json()
    assert detail["questionnaires"][0]["slug"] == "study"
    assert "eligibility" in detail["questionnaires"][0]["participant_information"]
    assert "instrument_source" not in detail["questionnaires"][0]["participant_information"]
    assert "questions" not in detail["questionnaires"][0]
    assert survey["questions"] == []
    assert public.get(material_url).status_code == 404
    material_consent = {"consent": True, "consent_version": survey["consent_version"], "submission": "audit-material-session-01"}
    consented = start("/api/surveys/study/responses", material_consent).json()
    questions = consented["questions"]
    assert "coding" not in questions[0]
    assert questions[0]["materials"] == [attachment, audio_attachment]
    assert questions[0]["content_blocks"] == canvas
    assert questions[0]["background"] == background
    prefix = "/materials/session/" + consented["material_access"] + "/"
    material_url, audio_url, background_url = [url.replace("/materials/", prefix) for url in (material_url, audio_url, background_url)]
    assert public.get(background_url).content == image
    with zipfile.ZipFile(io.BytesIO(first.get(route + "/research-package.zip").content)) as package:
        assert package.read("materials/" + bg_id) == image

    assert "'self' blob:" in first.get("/?admin=1").headers["Content-Security-Policy"]
    assert "blob:" not in public.get("/?survey=study").headers["Content-Security-Policy"]
    audio_playback = public.get(audio_url, headers={"Range": "bytes=0-11"})
    assert audio_playback.status_code == 206 and audio_playback.headers["Content-Type"] == "audio/wav"
    assert audio_playback.content == sound.getvalue()[:12]
    assert public.get(material_url).content == pdf
    partial = public.get(material_url, headers={"Range": "bytes=0-4"})
    assert partial.status_code == 206 and partial.content == b"%PDF-"
    assert public.get(material_url, headers={"Range": "bytes=100-"}).status_code == 416
    assert survey["experience"]["theme"] == "forest"
    assert survey["experience"]["font"] == "humanist"
    assert survey["experience"]["appearance"]["heading_font"] == "classic"
    assert survey["experience"]["feedback_every"] == 2
    assert survey["experience"]["completion_animation"] is False
    answer = {"consent": True, "consent_version": survey["consent_version"],
              "answers": [1], "submission": material_consent["submission"]}
    submit = "/api/surveys/study/responses"
    assert public.post(submit, json=answer | {"consent": False}).status_code == 422
    assert public.post(submit, json=answer | {"consent_version": "0" * 64}).status_code == 409
    identity = {"name": "Test Participant", "student_id": "TEST-123"}
    assert public.post(submit, json=answer | {"identity": identity}).status_code == 422
    assert start(submit, answer).status_code == 200
    assert public.post(submit, json=answer).status_code == 200
    assert public.post(submit, json=answer).status_code == 200
    workspace = first.get("/api/admin/workspace").json()
    assert next(item for item in workspace["instruments"] if item["slug"] == "study")["responses"] == 1
    assert next(item for item in workspace["instruments"] if item["slug"] == "study")["published"]
    assert sum(day["responses"] for day in workspace["daily"]) == 1
    assert other.get("/api/admin/workspace").json()["instruments"] == []
    assert not any(day["responses"] for day in other.get("/api/admin/workspace").json()["daily"])
    reviews = first.get(route + "/participants").json()
    assert reviews["records"][0]["answers"] == [1] and reviews["has_more"] is False
    assert "student_id" not in reviews["records"][0]
    assert reviews["records"][0]["anonymous_label"] == "Anonymous#1"
    analysis = first.get(route + "/results").json()
    assert analysis["items"][0]["percentages"] == [0, 100]
    assert analysis["items"][0]["missing"] == 0
    assert analysis["items"][0]["chart"].startswith("data:image/svg+xml;base64,")
    assert other.get(route + "/participants").status_code == 404
    assert transition("paused").status_code == 200
    assert public.get(material_url).status_code == 404
    assert public.get("/api/studies").json()[0]["status"] == "paused"
    assert public.post(submit, json=answer | {"submission": "different-identifier-000"}).status_code == 409
    assert transition("open").status_code == 200
    bundle = first.get(route + "/protocol").json()
    assert len(bundle["raw_dataset"]) == 1
    assert bundle["raw_dataset"][0]["anonymous_label"] == "Anonymous#1"
    assert bundle["instrument"]["experience"] == survey["experience"]
    raw = json.dumps(bundle["raw_dataset"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert hashlib.sha256(raw.encode()).hexdigest() == bundle["dataset_sha256"]
    assert "Unclear,1,100.0" in first.get(route + "/summary.csv").text
    participant = bundle["raw_dataset"][0]["participant_id"]
    operation = route + "/participants/" + participant + "/disposition"
    assert other.post(operation, headers=headers, json={"action": "exclude", "reason": "Test"}).status_code == 404
    assert first.post(operation, headers=headers, json={"action": "exclude", "reason": "Test"}).status_code == 200
    review = first.get(route + "/participants").json()["records"][0]
    assert review["disposition"] == "exclude" and review["reason"] == "Test" and review["answers"] == [1]
    clean = first.get(route + "/protocol").json()
    assert clean["cleaned_dataset"] == []
    assert clean["dataset_sha256"] == bundle["dataset_sha256"]
    assert transition("closed").status_code == 200
    assert transition("archived").status_code == 200
    assert first.post(route + "/copy", json={"slug": "revision"}, headers=headers).status_code == 201
    revision = first.get("/api/admin/surveys/revision").json()
    assert revision["parent_slug"] == "study"
    assert revision["experience"] == survey["experience"]
    assert first.get(route).json()["consent_version"] == survey["consent_version"]
    identified_route = "/api/admin/surveys/revision"
    identified_payload = payload | {"slug": "revision", "experience": {"allow_identified": True}}
    assert first.put(identified_route, json=identified_payload, headers=headers).status_code == 200
    for status in ("ready", "open"):
        assert first.patch(identified_route, json={"status": status}, headers=headers).status_code == 200
    identified = public.get("/api/surveys/revision").json()
    assert identified["experience"]["allow_identified"] is True
    identified_submit = "/api/surveys/revision/responses"
    identified_answer = answer | {"consent_version": identified["consent_version"], "identity": identity}
    assert start(identified_submit, identified_answer).status_code == 200
    assert public.post(identified_submit, json=identified_answer).status_code == 200
    assert public.post(identified_submit, json=identified_answer).status_code == 200
    assert public.post(identified_submit, json=identified_answer | {"identity": None}).status_code == 409
    additional = answer | {"consent_version": identified["consent_version"], "submission": "anonymous-response-0001"}
    assert start(identified_submit, additional).status_code == 200
    assert public.post(identified_submit, json=additional).status_code == 200
    with db() as connection:
        assert [dict(row) for row in connection.execute("SELECT name, student_id FROM response_identity")] == [identity]
    additional = answer | {"consent_version": identified["consent_version"], "submission": "anonymous-response-0002"}
    assert start(identified_submit, additional).status_code == 200
    assert public.post(identified_submit, json=additional).status_code == 200
    identified_records = first.get(identified_route + "/participants").json()["records"]
    assert {item["anonymous_label"] for item in identified_records} == {None, "Anonymous#1", "Anonymous#2"}
    for path in ("/protocol", "/summary.csv"):
        result = first.get(identified_route + path)
        assert result.status_code == 200
        assert identity["name"] not in result.text and identity["student_id"] not in result.text
    assert other.put(f"/api/admin/projects/{pid}", json=data, headers=headers).status_code == 404
    assert first.put(f"/api/admin/projects/{pid}", json=data | {"title": "Updated project"}, headers=headers).status_code == 200
    assert first.patch(f"/api/admin/projects/{pid}/archive", json={"archived": True}, headers=headers).status_code == 409
    extended = payload | {"slug": "extended", "experience": {"allow_anonymous_withdrawal": True}, "questions": [
        {"title": "Group", "variable": "group", "kind": "likert", "scale": "ordinal", "options": ["A", "B"]},
        {"title": "Agree?", "kind": "likert", "scale": "ordinal", "options": ["No", "Yes"]},
        {"title": "Choose all", "kind": "multiple", "options": ["One", "Two"]},
        {"title": "Score", "kind": "number", "scale": "ratio", "minimum": 0, "maximum": 100},
        {"title": "Notes", "kind": "text", "required": False},
        {"title": "Preference", "kind": "ranking", "options": ["First", "Second"]},
        {"title": "Matrix", "kind": "matrix", "options": ["Low", "High"], "rows": ["A", "B"]},
        {"title": "Follow-up", "kind": "text", "show_if": {"variable": "group", "option": 0}},
    ]}
    ext_route = "/api/admin/surveys/extended"
    assert first.post("/api/admin/surveys", json=extended, headers=headers).status_code == 201
    draft_version = first.get(ext_route).json()["consent_version"]
    pilot_answer = {"consent": True, "consent_version": draft_version, "submission": "pilot-submission-0001",
                    "answers": [0, 1, [0, 1], 2.5, None, [0, 1], {"0": 0, "1": 1}, "Observed"]}
    assert other.post(ext_route + "/pilot-responses", json=pilot_answer, headers=headers).status_code == 404
    assert first.post(ext_route + "/pilot-responses", json=pilot_answer, headers=headers).status_code == 201
    pilot = first.get(ext_route + "/pilot-responses").json()
    assert len(pilot["records"]) == 1 and draft_version in pilot["versions"]
    assert first.get(ext_route + "/results").json()["total"] == 0
    for next_status in ("ready", "open"):
        assert first.patch(ext_route, json={"status": next_status}, headers=headers).status_code == 200
    assert first.get(ext_route + "/versions").json()[0]["checksum"]
    online = "/api/surveys/extended/responses"
    assert public.post(online, json=pilot_answer | {"answers": [0, 1, [0, 0], 2.5, None, [0, 1], {"0": 0, "1": 1}, "Observed"]}).status_code == 422
    assert start(online, pilot_answer).status_code == 200
    assert public.post(online, json=pilot_answer).status_code == 200
    paper = {"reference": "P001", "consent": True, "answers": [1, None, [1], 4.5, "=test", [1, 0], {"0": 1, "1": 0}, None]}
    batch = {"consent_version": draft_version, "records": [paper, paper]}
    assert first.post(ext_route + "/paper-responses", json=batch, headers=headers).status_code == 409
    assert first.get(ext_route + "/results").json()["total"] == 1
    assert first.post(ext_route + "/paper-responses", json=batch | {"records": [paper]}, headers=headers).status_code == 201
    results = first.get(ext_route + "/results").json()
    assert results["total"] == 2 and results["items"][3]["numeric"]["mean"] == 3.5
    assert results["items"][7]["not_applicable"] == 1 and results["items"][7]["missing"] == 0
    assert results["items"][1]["missing"] == 1 and results["items"][2]["percentages"] == [50, 100]
    assert results["items"][5]["percentages"] == [50, 50] and results["items"][6]["rows"][0]["counts"] == [1, 1]
    assert first.get(ext_route + "/results?source=paper").json()["total"] == 1
    interval = first.get(ext_route + "/results?intervals=true").json()["items"][0]["intervals"][0]
    assert interval == [9.45, 90.55]
    coefficient = {"items": [0, 1], "confirm_construct": True}
    estimate = first.post(ext_route + "/reliability", json=coefficient, headers=headers).json()
    assert estimate["complete"] == 1 and estimate["missing"] == 1 and estimate["alpha"] is None
    assert first.post(ext_route + "/reliability", json=coefficient | {"items": [0, 2]}, headers=headers).status_code == 422
    assert other.post(ext_route + "/reliability", json=coefficient, headers=headers).status_code == 404
    tab = first.get(ext_route + "/cross-tabulation?row=0&column=1").json()
    assert tab["complete_pairs"] == 1 and tab["missing_pairs"] == 1 and tab["counts"] == [[0, 1], [0, 0]]
    paper_tab = first.get(ext_route + "/cross-tabulation?row=0&column=1&source=paper").json()
    online_tab = first.get(ext_route + "/cross-tabulation?row=0&column=1&source=online").json()
    assert (paper_tab["complete_pairs"] + paper_tab["missing_pairs"]) == 1
    assert (online_tab["complete_pairs"] + online_tab["missing_pairs"]) == 1
    paper_alpha = first.post(ext_route + "/reliability?source=paper", json=coefficient, headers=headers).json()
    assert paper_alpha["complete"] + paper_alpha["missing"] == 1
    assert first.get(ext_route + "/summary.csv?source=paper").text != first.get(ext_route + "/summary.csv").text

    assert public.post("/api/surveys/extended/withdraw", json={"code": pilot_answer["submission"]}).status_code == 200
    assert first.get(ext_route + "/results").json()["total"] == 1
    raw = first.get(ext_route + "/responses.csv")
    assert raw.status_code == 200 and "P001" in raw.text and "'=test" in raw.text
    xlsx = first.get(ext_route + "/responses.xlsx")
    assert xlsx.status_code == 200, xlsx.text[:200]
    book = load_workbook(io.BytesIO(xlsx.content), read_only=True)
    assert any(cell.value == "=test" and cell.data_type == "s" for row in book.active.rows for cell in row)
    book.close()
    assert other.get(ext_route + "/research-package.zip").status_code == 404
    archive = first.get(ext_route + "/research-package.zip")
    assert archive.status_code == 200
    with zipfile.ZipFile(io.BytesIO(archive.content)) as package:
        assert len(json.loads(package.read("research-record.json"))["cleaned_dataset"]) == 1
        for line in package.read("SHA256SUMS").decode().splitlines():
            checksum, filename = line.split("  ", 1)
            assert hashlib.sha256(package.read(filename)).hexdigest() == checksum
    scheduled = payload | {"slug": "scheduled", "experience": {"opens_at": "2099-01-01T00:00",
                                                                  "closes_at": "2099-01-02T00:00"}}
    scheduled_route = "/api/admin/surveys/scheduled"
    assert first.post("/api/admin/surveys", json=scheduled, headers=headers).status_code == 201
    for next_status in ("ready", "open"):
        assert first.patch(scheduled_route, json={"status": next_status}, headers=headers).status_code == 200
    assert public.get("/api/surveys/scheduled").status_code == 404
    assert not any(item["slug"] == "scheduled" for item in public.get("/api/surveys").json())
    assert any(item["slug"] == "scheduled" and item["status"] == "scheduled"
               for item in public.get(f"/api/studies/{pid}").json()["questionnaires"])
    identified_row = next(item for item in identified_records if item["has_identity"])
    lookup = identified_route + "/participants/" + identified_row["participant_id"] + "/identity"
    assert other.get(lookup).status_code == 404
    assert first.get(lookup).json() == identity
    quiz_route = "/api/admin/surveys/knowledge-quiz"
    quiz_public = "/api/surveys/knowledge-quiz"
    quiz = payload | {"instrument_type": "quiz", "slug": "knowledge-quiz", "title": "Knowledge quiz", "questions": [
        {"title": "Choose one", "options": ["A", "B"], "grading": {"points": 2, "answers": [1]},
         "canvas_layout": "compact"},
        {"title": "Choose both", "kind": "multiple", "options": ["A", "B", "C"], "grading": {"points": 3, "answers": [0, 2]}},
        {"title": "Comment", "kind": "text", "required": False},
    ]}
    assert first.post("/api/admin/surveys", json=quiz | {"instrument_type": "survey"}, headers=headers).status_code == 422
    assert first.post("/api/admin/surveys", json=quiz, headers=headers).status_code == 201
    assert first.put(quiz_route, json=quiz | {"instrument_type": "survey", "questions": [
        {"title": "Choose one", "options": ["A", "B"]},
    ]}, headers=headers).status_code == 422
    for status in ("ready", "open"):
        assert first.patch(quiz_route, json={"status": status}, headers=headers).status_code == 200
    quiz_version = public.get(quiz_public).json()
    assert quiz_version["instrument_type"] == "quiz" and quiz_version["questions"] == []
    assert all(item["slug"] != "knowledge-quiz" for item in public.get("/api/surveys").json())
    assert all(item["slug"] != "knowledge-quiz" for item in public.get(f"/api/studies/{pid}").json()["questionnaires"])
    quiz_answer = answer | {"answers": [1, [2, 0], None], "consent_version": quiz_version["consent_version"]}
    quiz_start = start(quiz_public + "/responses", quiz_answer)
    assert quiz_start.status_code == 200
    assert quiz_start.json()["questions"][0]["canvas_layout"] == "compact"
    assert all("grading" not in question for question in quiz_start.json()["questions"])
    assert public.post(quiz_public + "/responses", json=quiz_answer).json() == {"saved": True, "score": {"earned": 5, "possible": 5}}
    assert public.post(quiz_public + "/responses", json=quiz_answer).json() == {"saved": True, "score": {"earned": 5, "possible": 5}}
    partial_quiz = quiz_answer | {"submission": "quiz-partial-answer-0001", "answers": [1, [0], None]}
    assert start(quiz_public + "/responses", partial_quiz).status_code == 200
    assert public.post(quiz_public + "/responses", json=partial_quiz).json()["score"] == {"earned": 2, "possible": 5}
    assert other.get(quiz_route + "/participants").status_code == 404
    assert {row["score"]["earned"] for row in first.get(quiz_route + "/participants").json()["records"]} == {2, 5}
    assert first.get(quiz_route + "/results").json()["quiz_scores"] == {
        "attempts": 2, "possible": 5, "mean": 3.5, "median": 3.5,
        "distribution": [{"earned": 2, "count": 1}, {"earned": 5, "count": 1}]}
    scores_csv = first.get(quiz_route + "/scores.csv")
    assert scores_csv.status_code == 200 and "Points earned,Points possible" in scores_csv.text
    assert {line.rsplit(",", 2)[-2] for line in scores_csv.text.splitlines()[1:]} == {"2", "5"}
    assert public.get(quiz_route + "/scores.csv").status_code == 401
    assert other.get(quiz_route + "/scores.csv").status_code == 404
    assert first.get(quick_route + "/scores.csv").status_code == 404
    attempt = next(row for row in first.get(quiz_route + "/participants").json()["records"] if row["score"]["earned"] == 2)
    assert first.post(quiz_route + "/participants/" + attempt["participant_id"] + "/disposition",
                      json={"action": "exclude", "reason": "Test exclusion from quiz analysis"}, headers=headers).status_code == 200
    assert first.get(quiz_route + "/results").json()["quiz_scores"]["attempts"] == 1
    assert len(first.get(quiz_route + "/scores.csv").text.splitlines()) == 2

    assert first.post(quiz_route + "/copy", json={"slug": "quiz-copy"}, headers=headers).status_code == 201
    assert first.get("/api/admin/surveys/quiz-copy").json()["instrument_type"] == "quiz"
    assert first.put(quiz_route, json=quiz, headers=headers).status_code == 409

    timed_draft = quiz | {"slug": "timed-quiz", "questions": [
        {"title": "Timed choice", "options": ["A", "B"], "time_limit_seconds": 30, "variable": "timed_out_items",
         "grading": {"points": 2, "answers": [0]}},
        {"title": "Untimed choice", "options": ["A", "B"], "grading": {"points": 1, "answers": [1]}},
    ]}
    timed_route = "/api/admin/surveys/timed-quiz"
    assert first.post("/api/admin/surveys", headers=headers, json=timed_draft | {"questions": [
        timed_draft["questions"][0] | {"time_limit_seconds": 0}
    ]}).status_code == 422
    assert first.post("/api/admin/surveys", headers=headers, json=timed_draft).status_code == 201
    for status in ("ready", "open"):
        assert first.patch(timed_route, json={"status": status}, headers=headers).status_code == 200
    timed_public = "/api/surveys/timed-quiz"
    timed_version = public.get(timed_public).json()
    assert timed_version["timed_questions"] is True and timed_version["questions"] == []
    timed_payload = answer | {"consent_version": timed_version["consent_version"], "answers": [None, 1]}
    timed_submit = timed_public + "/responses"
    assert public.post(timed_submit, json=timed_payload).status_code == 422
    for flags in ([1], [0, 0], [2]):
        assert public.post(timed_submit, json=timed_payload | {"timed_out": flags}).status_code == 422
    assert public.post(timed_submit, json=timed_payload | {"answers": [0, 1], "timed_out": [0]}).status_code == 422
    timed_payload["timed_out"] = [0]
    assert public.post(timed_submit, json=timed_payload).status_code == 409
    clock = time.time() - 31
    def timed_action(action, sequence=0, value=None):
        form = {field: timed_payload[field] for field in ("consent", "consent_version", "submission")}
        return public.post(timed_public + "/timed/0", json=form | {"action": action, "sequence": sequence, "answer": value})
    with patch("backend.app.time.time", return_value=clock):
        assert start(timed_submit, timed_payload).status_code == 200
        assert start(timed_submit, timed_payload).status_code == 200
        assert public.post(timed_submit, json=timed_payload).status_code == 409
        assert timed_action("start").json()["remaining_ms"] == 30000
    with patch("backend.app.time.time", return_value=clock + 10):
        assert timed_action("start").json()["remaining_ms"] == 20000
    with patch("backend.app.time.time", return_value=clock + 31):
        assert timed_action("finish", 1, 0).json()["timed_out"] is True
    assert public.post(timed_submit, json=timed_payload).json()["score"] == {"earned": 1, "possible": 3}
    assert public.post(timed_submit, json=timed_payload).status_code == 200
    assert public.post(timed_submit, json=timed_payload | {"timed_out": []}).status_code == 409
    assert first.get(timed_route + "/participants").json()["records"][0]["timed_out"] == [0]
    assert first.get(timed_route + "/protocol").json()["raw_dataset"][0]["timed_out"] == [0]
    timed_csv = first.get(timed_route + "/responses.csv").text
    csv_rows = list(csv.reader(io.StringIO(timed_csv)))
    assert csv_rows[0][-3:] == ["timed_out_items", "q002", "_timed_out_items"]
    assert json.loads(csv_rows[1][-1]) == ["timed_out_items"]
    timed_stats = first.get(timed_route + "/results").json()["items"]
    assert timed_stats[0]["timed_out"] == timed_stats[0]["missing"] == 1
    assert "timed_out" not in timed_stats[1]
    assert first.get(timed_route + "/results?source=paper").json()["items"][0]["timed_out"] == 0
    summary_rows = list(csv.DictReader(io.StringIO(first.get(timed_route + "/summary.csv").content.decode("utf-8-sig"))))
    timed_summary = next(row for row in summary_rows if row["Question"] == "Timed choice")
    assert timed_summary["Timed out"] == timed_summary["Missing"] == timed_summary["Included responses"] == "1"
    assert timed_summary["Answered"] == "0" and not timed_summary["Percentage"]
    workbook = load_workbook(io.BytesIO(first.get(timed_route + "/responses.xlsx").content), read_only=True)
    timed_rows = list(workbook.active.values)
    assert timed_rows[0][-1] == "_timed_out_items" and json.loads(timed_rows[1][-1]) == ["timed_out_items"]
    workbook.close()
    timed_record = first.get(timed_route + "/participants").json()["records"][0]
    exclude_timed = timed_route + "/participants/" + timed_record["participant_id"] + "/disposition"
    assert first.post(exclude_timed, json={"action": "exclude", "reason": "Test exclusion"}, headers=headers).status_code == 200
    assert first.get(timed_route + "/results").json()["items"][0]["timed_out"] == 0
    assert first.get(timed_route + "/protocol").json()["raw_dataset"][0]["timed_out"] == [0]

    recorded_timing = first.get(timed_route + "/protocol").json()["raw_dataset"][0]["timing_evidence"][0]
    assert recorded_timing["sealed_epoch"] > recorded_timing["deadline_epoch"]
    metrics = first.get(timed_route + "/results").json()["collection_metrics"]
    assert metrics["consented_starts"] == metrics["submitted"] == 1 and metrics["completion_rate"] == 100
    assert start(timed_submit, timed_payload).status_code == 409

    accepted_attempt = timed_payload | {"submission": "predeadline-answer-0001", "answers": [0, 1], "timed_out": []}
    timing_credentials = {field: accepted_attempt[field] for field in ("consent", "consent_version", "submission")}
    with patch("backend.app.time.time", return_value=clock):
        assert start(timed_submit, accepted_attempt).status_code == 200
        assert public.post(timed_public + "/timed/0", json=timing_credentials | {"action": "start"}).json()["remaining_ms"] == 30000
    with patch("backend.app.time.time", return_value=clock + 5):
        assert public.post(timed_public + "/timed/0", json=timing_credentials | {"action": "save", "sequence": 2, "answer": 0}).json()["answer"] == 0
        assert public.post(timed_public + "/timed/0", json=timing_credentials | {"action": "save", "sequence": 1, "answer": 1}).json()["answer"] == 0
    with patch("backend.app.time.time", return_value=clock + 31):
        confirmed = public.post(timed_public + "/timed/0", json=timing_credentials | {"action": "finish", "sequence": 3, "answer": 1}).json()
        assert confirmed["sealed"] is True and confirmed["answer"] == 0 and confirmed["timed_out"] is False
    assert public.post(timed_submit, json=accepted_attempt | {"answers": [1, 1]}).status_code == 409
    assert public.post(timed_submit, json=accepted_attempt).json()["score"] == {"earned": 3, "possible": 3}

    invitation_survey = "/api/admin/surveys/restricted-study"
    invitation_payload = payload | {"slug": "restricted-study", "experience": {"recruitment_mode": "invitation"},
        "questions": [{"title": "Invitation question", "kind": "text"}]}
    assert first.post("/api/admin/surveys", headers=headers, json=invitation_payload).status_code == 201
    assert other.post(invitation_survey + "/recruitment-codes", json={"count": 1}, headers=headers).status_code == 404
    issued = first.post(invitation_survey + "/recruitment-codes", json={"count": 2}, headers=headers)
    assert issued.status_code == 201
    code, unused_code = issued.json()["codes"]
    for status in ("ready", "open"):
        assert first.patch(invitation_survey, json={"status": status}, headers=headers).status_code == 200
    invite_path = "/api/surveys/restricted-study"
    assert all(item["slug"] != "restricted-study" for item in public.get("/api/surveys").json())
    invite_answer = answer | {"consent_version": public.get(invite_path).json()["consent_version"], "answers": ["Test"]}
    assert public.get(invite_path).json()["questions"] == []
    denied = start(invite_path + "/responses", invite_answer)
    assert denied.status_code == 403 and "questions" not in denied.json()
    assert start(invite_path + "/responses", invite_answer, code).status_code == 200
    assert start(invite_path + "/responses", invite_answer).status_code == 200
    assert start(invite_path + "/responses", invite_answer | {"submission": "different-invite-attempt"}, code).status_code == 403
    assert start(invite_path + "/responses", invite_answer | {"submission": "abandoned-invited-attempt"}, unused_code).status_code == 200
    assert public.post(invite_path + "/responses", json=invite_answer).status_code == 200
    assert first.get(invitation_survey + "/results").json()["collection_metrics"]["completion_rate"] == 50

    branching = payload | {"slug": "branch-reliability", "questions": [
        {"title": "Driver", "options": ["Yes", "No"], "variable": "driver"},
        {"title": "Shown only after Yes", "kind": "likert", "scale": "ordinal", "options": ["Low", "High"],
         "show_if": {"variable": "driver", "option": 0}, "time_limit_seconds": 60},
        {"title": "Always shown", "kind": "likert", "scale": "ordinal", "options": ["Low", "High"]},
    ]}
    branch_admin = "/api/admin/surveys/branch-reliability"
    branch_public = "/api/surveys/branch-reliability"
    assert first.post("/api/admin/surveys", headers=headers, json=branching).status_code == 201
    for status in ("ready", "open"):
        assert first.patch(branch_admin, json={"status": status}, headers=headers).status_code == 200
    skipped = answer | {"consent_version": public.get(branch_public).json()["consent_version"], "answers": [1, None, 0]}
    assert start(branch_public + "/responses", skipped).status_code == 200
    credentials = {key: skipped[key] for key in ("submission", "consent", "consent_version")}
    assert public.post(branch_public + "/timed/1", json=credentials | {"action": "start"}).status_code == 200
    assert public.post(branch_public + "/timed/1", json=credentials | {
        "action": "finish", "sequence": 1, "answer": 1}).json()["sealed"]
    assert public.post(branch_public + "/responses", json=skipped).status_code == 200
    record = first.get(branch_admin + "/protocol").json()["raw_dataset"][0]
    assert record["answers"] == [1, None, 0] and "timed_out" not in record
    evidence = record["timing_evidence"][0]
    assert evidence["position"] == 1 and evidence["sealed_epoch"] <= evidence["deadline_epoch"]
    assert evidence["complete_answer_recorded"] is True and evidence["included_in_final_branch"] is False
    pairs = first.get(branch_admin + "/cross-tabulation?row=1&column=2").json()
    assert pairs["not_applicable_pairs"] == 1 and pairs["missing_pairs"] == 0
    scale = first.post(branch_admin + "/reliability", json={"items": [1, 2], "confirm_construct": True}, headers=headers).json()
    assert scale["not_applicable"] == 1 and scale["missing"] == 0
    summary = list(csv.DictReader(io.StringIO(first.get(branch_admin + "/summary.csv").content.decode("utf-8-sig"))))
    hidden = next(row for row in summary if row["Question"] == "Shown only after Yes")
    assert hidden["Not applicable"] == "1" and hidden["Answered"] == hidden["Missing"] == "0"

    coding_survey = payload | {"slug": "export-coding", "questions": [
        {"title": "Scale item one", "kind": "likert", "scale": "ordinal",
         "options": ["Low", "Unable to judge / not enough information", "High"], "variable": "Source"},
        {"title": "Scale item two", "kind": "likert", "scale": "ordinal",
         "options": ["Low", "High", "Outside my experience"], "variable": "consent_version"},
        {"title": "Comment", "kind": "text", "required": False, "variable": "question_source"},
    ]}
    coding_admin = "/api/admin/surveys/export-coding"
    coding_public = "/api/surveys/export-coding"
    assert first.post("/api/admin/surveys", headers=headers, json=coding_survey).status_code == 201
    assert first.patch(coding_admin, json={"status": "open"}, headers=headers).status_code == 200
    version = public.get(coding_public).json()["consent_version"]
    for index, values in enumerate(([0, 0, None], [2, 1, None], [1, 2, None])):
        entry = answer | {"submission": f"test-scaling-codes-{index:02}", "consent_version": version, "answers": values}
        assert start(coding_public + "/responses", entry).status_code == 200
        assert public.post(coding_public + "/responses", json=entry).status_code == 200
    scoring = {"items": [0, 1], "confirm_construct": True, "unscored_options": {"1": [2]}}
    reliability = first.post(coding_admin + "/reliability", headers=headers, json=scoring).json()
    assert reliability["complete"] == 2 and reliability["unscored"] == 1 and reliability["missing"] == 0
    assert reliability["alpha"] == 1 and reliability["option_scores"] == {"0": {"0": 0, "2": 1}, "1": {"0": 0, "1": 1}}
    assert first.post(coding_admin + "/reliability", headers=headers, json=scoring | {
        "unscored_options": {"1": [3]}}).status_code == 422
    assert first.post(coding_admin + "/reliability", headers=headers, json=scoring | {
        "unscored_options": {"0": [], "1": []}}).json()["complete"] == 3
    all_rows = first.get(coding_admin + "/protocol").json()
    assert any(entry["answers"] == [1, 2, None] for entry in all_rows["raw_dataset"])
    assert [item["column"] for item in all_rows["answer_columns"]] == [
        "question_Source_2", "question_consent_version", "question_source"]
    csv_export = first.get(coding_admin + "/responses.csv").content
    columns = next(csv.reader(io.StringIO(csv_export.decode("utf-8-sig"))))
    assert len(columns) == len({column.casefold() for column in columns})
    workbook = load_workbook(io.BytesIO(first.get(coding_admin + "/responses.xlsx").content), read_only=True)
    assert list(next(workbook.active.values)) == columns
    workbook.close()
    with zipfile.ZipFile(io.BytesIO(first.get(coding_admin + "/research-package.zip").content)) as archive:
        assert archive.read("raw-responses.csv") == csv_export
    assert public.post(invite_path + "/responses", content=b"x" * (1024 * 1024 + 1)).status_code == 413


    disposable = first.post(upload, params={"filename": "remove-me.pdf"}, content=pdf, headers=headers).json()
    file_question = {"title": "Material check", "kind": "text", "materials": [disposable]}
    for file_slug in ("file-one", "file-two"):
        record = payload | {"slug": file_slug, "questions": [file_question]}
        assert first.post("/api/admin/surveys", json=record, headers=headers).status_code == 201
    detached = payload | {"questions": [{"title": "Material check", "kind": "text", "content_blocks": []}]}
    assert first.put("/api/admin/surveys/file-one", json=detached | {"slug": "file-one"}, headers=headers).status_code == 200
    assert first.get(upload + "/" + disposable["id"]).status_code == 200
    assert first.put("/api/admin/surveys/file-two", json=detached | {"slug": "file-two"}, headers=headers).status_code == 200
    assert first.get(upload + "/" + disposable["id"]).status_code == 404
    assert first.post(route + "/copy", json={"slug": "material-revision"}, headers=headers).status_code == 201
    assert first.put("/api/admin/surveys/material-revision", json=detached | {"slug": "material-revision"}, headers=headers).status_code == 200
    assert first.get(upload + "/" + attachment["id"]).status_code == 200
    assert first.get(upload + "/" + bg_id).status_code == 200
    draft_bg = first.post(upload, params={"filename": "draft-background.png"}, content=image, headers=headers).json()
    background_draft = detached | {"slug": "change-background", "questions": [
        {"title": "Background check", "kind": "text", "background": {"kind": "image", "material_id": draft_bg["id"]}}
    ]}
    assert first.post("/api/admin/surveys", json=background_draft, headers=headers).status_code == 201
    for setting in ({"kind": "preset", "palette": "sage"}, {"kind": "color", "color": "#202040"}):
        background_draft["questions"][0]["background"] = setting
        bg_route = "/api/admin/surveys/change-background"
        assert first.put(bg_route, json=background_draft, headers=headers).status_code == 200
        assert first.get(bg_route).json()["questions"][0]["background"] == setting
    assert first.get(upload + "/" + draft_bg["id"]).status_code == 404
    fields = [{"key": "full_name", "label": "Full name"}, {"key": "campus_id", "label": "Campus ID"}]
    custom = {"fields": {"full_name": "Private test name", "campus_id": "Private test ID"}}
    for mode in ("anonymous", "identified", "choice"):
        mode_slug = f"identity-{mode}"
        mode_route = f"/api/admin/surveys/{mode_slug}"
        settings = {"participation_mode": mode, "identity_fields": [] if mode == "anonymous" else fields}
        assert first.post("/api/admin/surveys", json=payload | {"slug": mode_slug, "experience": settings}, headers=headers).status_code == 201
        for status in ("ready", "open"):
            assert first.patch(mode_route, json={"status": status}, headers=headers).status_code == 200
        published = public.get(f"/api/surveys/{mode_slug}").json()
        assert published["experience"]["participation_mode"] == mode
        mode_answer = answer | {"consent_version": published["consent_version"]}
        mode_submit = f"/api/surveys/{mode_slug}/responses"
        assert start(mode_submit, mode_answer).status_code == 200
        assert public.post(mode_submit, json=mode_answer).status_code == (422 if mode == "identified" else 200)
        private_answer = mode_answer | {"submission": "identified-test-response"}
        assert public.post(mode_submit, json=private_answer | {"identity": {"fields": {"full_name": "Incomplete"}}}).status_code == 422
        assert start(mode_submit, private_answer).status_code == 200
        assert public.post(mode_submit, json=private_answer | {"identity": custom}).status_code == (422 if mode == "anonymous" else 200)
        paper_route = mode_route + "/paper-responses"
        paper = {"reference": "IDENTITY-PAPER", "consent": True, "answers": [1]}
        batch = {"consent_version": mode_answer["consent_version"], "records": [paper]}
        if mode == "identified":
            assert first.post(paper_route, json=batch, headers=headers).status_code == 422
            batch["records"] = [paper | {"identity": custom}]
        assert first.post(paper_route, json=batch, headers=headers).status_code == 201
        records = first.get(mode_route + "/participants").json()["records"]
        assert all(bool(row["anonymous_label"]) != row["has_identity"] for row in records)
        for row in (row for row in records if row["has_identity"]):
            path = mode_route + "/participants/" + row["participant_id"] + "/identity"
            assert other.get(path).status_code == 404
            assert first.get(path).json() == {"fields": [
                {"label": field["label"], "value": custom["fields"][field["key"]]} for field in fields
            ]}
        protocol = first.get(mode_route + "/protocol").text
        assert all(value not in protocol for value in custom["fields"].values())
    invalid_policy = payload | {"slug": "invalid-identity", "experience": {
        "participation_mode": "choice", "identity_fields": [fields[0], fields[0]],
    }}
    assert first.post("/api/admin/surveys", json=invalid_policy, headers=headers).status_code == 422
    assert other.get("/api/admin/audit").status_code == 403
    from backend.retention import due_retention, execute_retention

    with db() as connection:
        connection.execute("INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'admin')",
                           ("retention-admin", password_hash("test-only-password")))
    admin = TestClient(app, base_url="https://testserver")
    with patch("backend.accounts.auth_portal.provider_post", return_value={
        "success": True, "hostname": "testserver", "action": "research_auth",
    }):
        assert admin.post("/api/auth/login", headers=headers, json={
            "username": "retention-admin", "password": "test-only-password", "challenge": "retention-admin",
        }).status_code == 200
    plan = {"due": "2000-01-01", "reason": "Isolated retention test"}
    assert first.post(ext_route + "/retention", json=plan, headers=headers).status_code == 409
    for next_status in ("closed", "archived"):
        assert first.patch(ext_route, json={"status": next_status}, headers=headers).status_code == 200
    assert first.post(ext_route + "/retention", json=plan, headers=headers).status_code == 201
    plan_id = first.get(ext_route + "/retention").json()[0]["id"]
    decision = {"decision": "approve", "reason": "Independent review for isolated test"}
    assert first.patch(f"{ext_route}/retention/{plan_id}", json=decision, headers=headers).status_code == 403
    with db() as connection:
        assert not due_retention(connection)
    assert admin.patch(f"{ext_route}/retention/{plan_id}", json=decision, headers=headers).status_code == 200
    with db() as connection:
        assert len(due_retention(connection)) == 1
        assert execute_retention(connection)[0]["responses"] == 2
        assert connection.execute("SELECT COUNT(*) FROM response_starts WHERE survey='extended'").fetchone()[0] == 0
    assert not first.get(ext_route + "/protocol").json()["raw_dataset"]
    assert not first.get(ext_route + "/pilot-responses").json()["records"]
    assert first.get(ext_route + "/versions").json()[0]["checksum"]
    with db() as connection:
        assert execute_retention(connection) == []
    backup = Path(folder) / "private-backup.sqlite3"
    subprocess.run([sys.executable, "-B", "scripts/backup.py", os.environ["SURVEY_DB"], str(backup)], check=True)
    assert stat.S_IMODE(backup.stat().st_mode) == 0o600
    subprocess.run([sys.executable, "-B", "scripts/verify_backup.py", str(backup)], check=True)
    from backend.public_guard import PublicCollectionGuard
    from starlette.responses import JSONResponse
    from types import SimpleNamespace

    async def accepted(scope, receive, send):
        await JSONResponse({"ok": True})(scope, receive, send)

    limiter = TestClient(PublicCollectionGuard(accepted))
    with patch("backend.research.public_guard.time", new=SimpleNamespace(monotonic=lambda: 120)):
        for _ in range(120):
            assert limiter.post("/api/surveys/fixture/start", json={}).status_code == 200
        assert limiter.post("/api/surveys/fixture/start", json={}).status_code == 429
    admin.close()
    discard_slot = drafts_directory + "/" + named_slots[0][0]
    discard_revision = first.get(discard_slot).json()["revision"]
    assert first.delete(discard_slot, params={"revision": 0, "discard": True}, headers=headers).status_code == 409
    assert first.delete(discard_slot, params={"revision": discard_revision, "discard": True}, headers=headers).status_code == 200
    assert first.get(discard_slot).status_code == 410
    assert first.put(discard_slot, json=empty_work, headers=headers).status_code == 410
    assert other.get(discard_slot).json() is None

    for base in (payload, quiz):
        managed = base | {"slug": "schedule-" + base.get("instrument_type", "survey"), "title": "Schedule test"}
        slug = managed["slug"]
        path = "/api/admin/surveys/" + slug
        public_path = "/api/surveys/" + slug
        assert first.post("/api/admin/surveys", json=managed, headers=headers).status_code == 201
        for state in ("ready", "open"):
            assert first.patch(path, json={"status": state}, headers=headers).status_code == 200
        published_consent = public.get(public_path).json()["consent_version"]
        published_hash = first.get(path + "/versions").json()[0]["checksum"]
        started = {"consent": True, "consent_version": published_consent, "submission": "schedule-existing-attempt"}
        assert public.post(public_path + "/start", json=started).status_code == 200
        date_change = {"opens_at": "2090-01-01T10:00", "closes_at": "2090-01-02T10:00"}
        assert other.put(path + "/schedule", json=date_change, headers=headers).status_code == 404
        assert first.put(path + "/schedule", json=date_change | {"closes_at": "2090-01-01T09:00"}, headers=headers).status_code == 422
        assert first.put(path + "/schedule", json=date_change, headers=headers).json()["recruitment_status"] == "scheduled"
        assert public.get(public_path).status_code == 404
        assert public.post(public_path + "/start", json=started).status_code == 409
        assert first.patch(path, json={"status": "paused"}, headers=headers).status_code == 200
        assert first.put(path + "/schedule", json={"opens_at": None, "closes_at": None}, headers=headers).json()["recruitment_status"] == "paused"
        assert public.get(public_path).status_code == 404
        assert first.patch(path, json={"status": "open"}, headers=headers).status_code == 200
        assert public.get(public_path).json()["consent_version"] == published_consent
        assert public.post(public_path + "/start", json=started).status_code == 200
        exported = first.get(path + "/protocol").json()
        assert exported["published_version_sha256"] == published_hash
        assert len(exported["collection_schedule_changes"]) == 2
        assert first.patch(path, json={"status": "closed"}, headers=headers).status_code == 200
        assert public.get(public_path).status_code == 404
        assert first.put(path + "/schedule", json=date_change, headers=headers).status_code == 409
        assert first.delete(path, headers=headers).status_code == 409
        assert first.patch(path, json={"status": "archived"}, headers=headers).status_code == 200

    deleted = first.get("/api/admin/deleted-instruments").json()
    assert any(row["title"] == "First survey" and row["status"] == "deleted" for row in deleted)
    assert not other.get("/api/admin/deleted-instruments").json()
    assert public.get("/api/admin/deleted-instruments").status_code == 401
    for base in (payload, quiz):
        revoked = base | {"slug": "revoke-" + base.get("instrument_type", "survey"), "title": "Revocation test"}
        path = "/api/admin/surveys/" + revoked["slug"]
        public_path = "/api/surveys/" + revoked["slug"]
        assert first.post("/api/admin/surveys", json=revoked, headers=headers).status_code == 201
        for state in ("ready", "open", "paused"):
            assert first.patch(path, json={"status": state}, headers=headers).status_code == 200
        assert first.patch(path, json={"status": "revoked"}, headers=headers).status_code == 422
        change = {"status": "revoked", "reason": "Temporary lifecycle test"}
        assert other.patch(path, json=change, headers=headers).status_code == 404
        assert first.patch(path, json=change, headers=headers).status_code == 200
        assert first.get(path).json()["status"] == "revoked"
        assert public.get(public_path).status_code == 404
        assert first.get(path + "/results").status_code == 200
        assert first.patch(path, json={"status": "open"}, headers=headers).status_code == 409
        assert first.patch(path, json={"status": "archived"}, headers=headers).status_code == 200
    assert first.post(upload, params={"filename": "truncated.webm"}, content=b"\x1a\x45\xdf\xa3", headers=headers).status_code == 415
    unprepared = payload | {"slug": "unprepared-protocol", "project_id": None,
                            "questions": [{"title": "Fixture item", "kind": "text"}]}
    assert first.post("/api/admin/surveys", json=unprepared, headers=headers).status_code == 201
    unprepared_route = "/api/admin/surveys/unprepared-protocol"
    checks = first.get(unprepared_route + "/publication").json()["issues"]
    assert any(item["code"] == "protocol" and "sample_size" in item["fields"] for item in checks)
    assert other.get(unprepared_route + "/publication").status_code == 404
    assert "study protocol" in first.patch(unprepared_route, json={"status": "open"}, headers=headers).json()["detail"]
    saved_project = first.get(unprepared_route).json()["project_id"]
    assert first.put(f"/api/admin/projects/{saved_project}", json=data, headers=headers).status_code == 200
    assert first.get(f"/api/admin/projects/{saved_project}").json()["metadata"]["standalone"]
    assert first.get(unprepared_route + "/publication").json()["issues"] == []
    assert first.patch(unprepared_route, json={"status": "open"}, headers=headers).status_code == 200


    trash_reason = {"reason": "Collection retired for the integration test."}
    study_before = first.get(coding_admin + "/protocol").json()
    assert len(study_before["raw_dataset"]) == 3
    assert other.post(coding_admin + "/trash", json=trash_reason, headers=headers).status_code == 404
    assert first.post(coding_admin + "/trash", json=trash_reason,
                      headers=headers | {"Origin": "https://another.test"}).status_code == 403
    assert first.post(coding_admin + "/trash", json={"reason": "  "}, headers=headers).status_code == 422
    assert first.post(coding_admin + "/trash", json=trash_reason, headers=headers).status_code == 200
    assert first.post(coding_admin + "/trash", json=trash_reason, headers=headers).status_code == 200
    assert public.get(coding_public).status_code == 404
    assert first.patch(coding_admin, json={"status": "open"}, headers=headers).status_code == 409
    assert not any(item["slug"] == "export-coding" for item in first.get("/api/admin/surveys").json())
    assert not any(item["slug"] == "export-coding" for item in first.get("/api/admin/workspace").json()["instruments"])
    trashed, = [item for item in first.get("/api/admin/deleted-instruments").json() if item.get("slug") == "export-coding"]
    assert trashed["status"] == "deleted" and trashed["responses"] == 3 and trashed["retention_available"]
    assert not any(item.get("slug") == "export-coding" for item in other.get("/api/admin/deleted-instruments").json())
    assert first.get(coding_admin + "/protocol").json()["dataset_sha256"] == study_before["dataset_sha256"]
    entries = [event for event in first.get("/api/account/audit").json()
               if event["event"] == "survey_moved_to_trash" and event["target"] == "export-coding"]
    assert len(entries) == 1
    assert first.post("/api/admin/surveys", json=payload | {"slug": "trash-saved-draft"}, headers=headers).status_code == 201
    assert first.post("/api/admin/surveys/trash-saved-draft/trash", json=trash_reason, headers=headers).status_code == 200
    assert any(item.get("slug") == "trash-saved-draft" and not item["has_published_version"]
               for item in first.get("/api/admin/deleted-instruments").json())

    from backend.security import issue_session
    management = "/api/management"
    assert public.get("/admin2223?section=audit", follow_redirects=False).headers["location"] == (
        "/login?next=%2Fadmin2223%3Fsection%3Daudit")
    denied = other.get("/admin2223")
    assert denied.status_code == 403 and denied.headers["Cache-Control"] == "private, no-store"
    assert public.get(management + "/overview").status_code == 401
    for section in ("accounts", "projects", "instruments", "retention", "audit"):
        assert other.get(management + "/records/" + section).status_code == 403
    with db() as connection:
        operator_id = connection.execute("SELECT id FROM accounts WHERE username='retention-admin'").fetchone()["id"]
        operator_cookie = issue_session(connection, operator_id)
    operator = TestClient(app, base_url="https://testserver", cookies={"synsport_session": operator_cookie})
    landing = operator.get("/admin2223")
    assert landing.status_code in {200, 503} and landing.headers["Cache-Control"] == "private, no-store"
    overview = operator.get(management + "/overview").json()
    assert overview["counts"]["accounts"] == 3 and overview["counts"]["responses"] > 0
    for section in ("projects", "instruments", "retention", "audit"):
        listing = operator.get(management + "/records/" + section)
        assert listing.status_code == 200 and listing.json()["records"], listing.text
    accounts = operator.get(management + "/records/accounts", params={"search": "researcher_b", "status": "researcher"})
    row, = accounts.json()["records"]
    assert row["account_code"] == "SS0002" and row["active_sessions"] == 1
    assert "password_hash" not in row and "id" not in row
    target = management + "/accounts/" + row["account_code"]
    change = {"action": "make_admin", "reason": "Isolated permission test"}
    assert first.post(target, headers=headers, json=change).status_code == 403
    assert operator.post(target, json=change, headers=headers | {"Origin": "https://other.test"}).status_code == 403
    assert operator.post(management + "/accounts/" + overview["account_code"], json=change, headers=headers).status_code == 409
    assert operator.post(target, headers=headers, json=change).status_code == 200
    assert other.get("/api/auth/me").status_code == 401
    assert operator.get(management + "/records/accounts", params={"search": "SS0002"}).json()["records"][0]["role"] == "admin"
    assert operator.post(target, json=change | {"action": "make_researcher"}, headers=headers).status_code == 200
    events = [event for event in operator.get(management + "/records/audit", params={"search": "SS0002"}).json()["records"]
              if event["target"] == "SS0002"]
    assert [row["event"] for row in events] == ["account_make_researcher", "account_make_admin"]
    assert all(row["detail"] == change["reason"] for row in events)
    assert first.post("/api/auth/logout", headers=headers).status_code == 200
    assert first.get(route + "/protocol").status_code == 401
print("PASS: isolation, CSRF, lifecycle, consent, deduplication, export and exclusion")
