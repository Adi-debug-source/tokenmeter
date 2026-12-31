"""The adapters: each harness's logs read as its source writes them, from
the fixtures in tests/fixtures/, and the import format.
"""

import datetime as dt
import glob
import io
import json
import os
import shutil
import sqlite3
import sys
import unittest
import unittest.mock

from helpers import (FIXTURES, GOOD_IMPORT, Base, cli, cost_of, record, slurp, tm, usage,
                     zstd_compress)

from adapters import codex as codex_module
from adapters import (claude_code, deepseek_harness, gemini_cli, grok_build, hermes_agent, kilo_code,
                      kimi_code, opencode)
from adapters.common import parse_time


# The Codex reader rechecked against openai/codex at a098129 (1 November
# 2026). Since e72da2b, a response that ends incomplete has its usage added to
# the running total while the token_count that follows still carries the
# previous response as last_token_usage.
_CODEX_FIXTURE = "gen5_incomplete_response.jsonl"


def _codex_usage(inp, cached=0, written=0, out=0, reasoning=0):
    return {"input_tokens": inp, "cached_input_tokens": cached,
            "cache_write_input_tokens": written, "output_tokens": out,
            "reasoning_output_tokens": reasoning, "total_tokens": inp + out}


def _codex_count(total, last, at="2026-10-28T10:00:05.000Z"):
    return {"timestamp": at, "type": "event_msg",
            "payload": {"type": "token_count",
                        "info": {"total_token_usage": total, "last_token_usage": last,
                                 "model_context_window": 258400}, "rate_limits": None}}


def _codex_record(u, response="resp_1", at="2026-10-28T10:00:04.900Z"):
    return {"timestamp": at, "type": "token_usage_record",
            "payload": {"thread_id": "t1", "turn_id": "turn_1", "session_id": "t1",
                        "root_turn_id": "turn_1", "response_id": response, "usage": u,
                        "turn_token_usage": u, "thread_token_usage": u}}


def _codex_session(*lines, meta=None):
    head = [{"timestamp": "2026-10-28T10:00:00.000Z", "type": "session_meta",
             "payload": dict({"id": "t1", "session_id": "t1",
                              "cwd": "/Users/example/code/demo"}, **(meta or {}))},
            {"timestamp": "2026-10-28T10:00:00.100Z", "type": "turn_context",
             "payload": {"cwd": "/Users/example/code/demo", "model": "gpt-6.1-sol"}}]
    return head + list(lines)


def _codex_calls(path):
    tm.codex.reset()
    return list(tm.codex.records(path))


# Gemini CLI reader, rechecked against google-gemini/gemini-cli at 6814e00
# (30 October 2026). The reader was built from 2fe7c2d (25 September 2026); in
# between Gemini CLI began writing $patch lines and stopped writing the $set
# full-history checkpoint. The message records, and when tokens reach them,
# did not move. These tests pin the newer files to the per-call figures in
# tests/fixtures/gemini-cli/recheck-6814e00/expected.json.
_GEMINI_HERE = os.path.join(FIXTURES, "gemini-cli", "recheck-6814e00")


# OpenCode reader, rechecked against anomalyco/opencode at 8bca532
# (1 November 2026). The reader was built from b65de4d (26 September 2026); in
# between OpenCode stopped writing the v1 tables, copies each v1 session into
# the v2 tables on upgrade (leaving the v1 rows), keeps v2 sessions in
# session_v2, and gained a claude-agent provider that runs the user's own
# claude binary. These tests pin a database laid out as 8bca532 leaves one to
# the per-call figures in tests/fixtures/opencode/recheck-8bca532/expected.json.
_OPENCODE_HERE = os.path.join(FIXTURES, "opencode", "recheck-8bca532")


# Kimi Code reader, built from MoonshotAI/kimi-code at a2afdbc (30 October
# 2026). These tests pin the fixture sessions under tests/fixtures/kimi-code to
# the per-call figures in its expected.json: one usage.record per API call,
# its model taken from the llm.request of its own kind before it, a
# duplicated line and a forked session counted once, and the calls Kimi Code
# cannot record exactly left out and reported.
_KIMI_HERE = os.path.join(FIXTURES, "kimi-code")
_KIMI_WS = "wd_demo_f2d28b381d98"
_KIMI_A = "session_4c1f9e2a-7b3d-4e8a-9f61-2d5c8b0a3e17"
_KIMI_B = "session_9e0d7c6b-5a4f-4b3e-8d2c-1f0e9a8b7c65"


# The DeepSeek Harness reader: its session files read as the harness's source
# writes them (deepseek-ai/deepseek-harness ce7073d, 30 October 2026), from the
# fixtures in tests/fixtures/deepseek-harness/.
_DSH_HERE = os.path.join(FIXTURES, "deepseek-harness")
_DSH_DEMO = "--Users-example-code-demo--"
_DSH_S1 = "0f3b7c2e-5a91-4d6e-8c40-2b9e1d7a6f53"
_DSH_S2 = "7d1c3e5a-2f4b-4c6d-9e8f-0a1b2c3d4e5f"
_DSH_S3 = "4e8a2c6d-9b1f-4a3e-8d7c-5f0e2a4b6c8d"
_DSH_API = "--Users-example-code-api--"


class TestWorkflowAgents(Base):
    """Workflow agents write to <session>/subagents/workflows/<id>/, and only a
    file directly in a subagents folder was recognised as an agent's, so every
    workflow agent's calls were filed under a project named after its workflow
    and a session named after its own file, and written to the ledger so."""

    def setUp(self):
        super().setUp()
        self.write("sess-1.jsonl", record("msg_main", out=100))
        self.agent = os.path.join(self.projects, "sess-1", "subagents", "workflows",
                                  "wf_0001", "agent-a1.jsonl")
        os.makedirs(os.path.dirname(self.agent))
        with open(self.agent, "w") as f:
            f.write(record("msg_wf", out=200) + "\n")

    def test_a_workflow_agent_is_filed_under_its_session_and_project(self):
        ev = tm.scan_transcripts([self.agent])["msg_wf"]
        self.assertEqual((ev["project"], ev["session"], ev["sidechain"]),
                         ("-proj", "sess-1", True))
        overall, groups, *_ = tm.collect(tm.transcripts(), ledger=True)
        self.assertEqual(overall["calls"], 2)
        self.assertEqual(set(groups["project"]), {"-proj"})
        self.assertEqual(set(groups["session"]), {"sess-1"})
        self.assertEqual({(r["p"], r["c"]) for r in tm.read_ledger().values()},
                         {("-proj", "sess-1")})


class TestSessionPath(Base):
    """--session given a file filtered on the file's name, but Codex and Gemini CLI name a session
    by the id inside the file and a Claude Code agent's file by the session that started it, so
    each of them found nothing; and Gemini CLI's files were read as Claude Code's, whose test for
    its format matches their first line too."""

    def json_for(self, path, *flags):
        return json.loads(cli("--json", "--session", path, *flags))

    def test_an_agent_path_is_its_whole_session_with_or_without_the_ledger(self):
        """An agent's file was read alone while the session id it carries kept the session's other
        calls from the ledger, so the report said the session's own transcript was gone while it
        was on disk, and the same command without the ledger priced the agent alone."""
        self.write("sess-1.jsonl", record("msg_main", out=3000))
        sub = os.path.join(self.projects, "sess-1", "subagents", "agent-a.jsonl")
        flow = os.path.join(self.projects, "sess-1", "subagents", "workflows", "wf_1", "agent-b.jsonl")
        for path, mid in ((sub, "msg_a"), (flow, "msg_b")):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(record(mid, out=300) + "\n")
        cli()                                             # every call now in the ledger
        for agent in (sub, flow):
            for ledger in ([], ["--no-ledger"]):
                with self.subTest(agent=os.path.basename(agent), ledger=ledger):
                    got = self.json_for(agent, *ledger)
                    self.assertEqual((got["calls"], got["tokens"]["output"]), (3, 3600))
                    self.assertEqual((got["tokens_on_disk"], got["tokens_ledger_only"]), (3600, 0))
            text = cli("--session", agent)
            self.assertIn("kept by the ledger 3.6k · on disk now 3.6k\n", text)
            self.assertNotIn("gone", text)
        # Once the session's own transcript is deleted, its calls are gone.
        os.remove(os.path.join(self.projects, "sess-1.jsonl"))
        self.assertEqual(tm.claude_code.session_files(sub), [sub, flow])
        self.assertIn("kept by the ledger 3.6k · on disk now 600 · 3.0k from 1 session "
                      "whose transcripts are gone", cli("--session", sub))


class TestImport(Base):
    def events(self, *objs, name="events.jsonl"):
        p = os.path.join(self.tmp, name)
        with open(p, "w") as f:
            for o in objs:
                f.write((o if isinstance(o, str) else json.dumps(o)) + "\n")
        return p

    GOOD = GOOD_IMPORT

    def run_import(self, path, ledger=False):
        tm._IMPORTS[:] = [path]
        tm._ONLY[:] = ["import"]
        return tm.collect(tm.transcripts(), ledger=ledger)

    def test_prices_at_the_named_providers_rates(self):
        overall, groups, _, unknown = self.run_import(self.events(self.GOOD))
        want = (1000 * 2.0 + 9000 * 0.2 + 500 * 10.0) / 1e6
        self.assertAlmostEqual(overall["total"], want, places=12)
        self.assertEqual(set(groups["source"]), {"import"})
        self.assertFalse(unknown)

    def test_importing_twice_counts_once(self):
        p = self.events(self.GOOD)
        self.run_import(p, ledger=True)
        overall, *_ = self.run_import(p, ledger=True)
        self.assertEqual(overall["calls"], 1)

    def test_bad_lines_are_skipped_and_explained(self):
        p = self.events(self.GOOD, "not json",
                        {"id": "e2", "timestamp": "2026-09-20T10:00:00Z", "model": "gpt-5", "input": 5},
                        {"id": "e3", "timestamp": "2026-09-20T10:00:00Z", "provider": "openai",
                         "model": "gpt-5", "input": -5},
                        {"id": "e4", "timestamp": "yesterday", "provider": "openai", "model": "gpt-5",
                         "input": 5})
        overall, groups, _, unknown = self.run_import(p)
        self.assertEqual(overall["calls"], 1)
        problems = tm.importer.PROBLEMS[p]
        self.assertEqual(problems["skipped"], 4)
        text = " ".join(problems["examples"])
        self.assertIn("not valid JSON", text)
        self.assertIn("missing provider", text)
        self.assertIn("whole number", text)
        notes = " ".join(t for _, t in tm.report_notes(groups, unknown))
        self.assertIn("4 lines skipped", notes)

    def test_a_timestamp_reads_the_same_on_every_python(self):
        """Python 3.9's fromisoformat refuses a short offset, the basic format
        and a comma before the fraction, which 3.11 and later read, so the same
        import line was counted under Homebrew's python3 and skipped as an
        unreadable timestamp under /usr/bin/python3, the menu bar's."""
        utc = dt.timezone.utc
        plus1, minus530 = dt.timezone(dt.timedelta(hours=1)), dt.timezone(-dt.timedelta(hours=5.5))
        cases = {
            "2026-09-20T10:02:11+0100": dt.datetime(2026, 9, 20, 10, 2, 11, tzinfo=plus1),
            "20260920T100211Z": dt.datetime(2026, 9, 20, 10, 2, 11, tzinfo=utc),
            "2026-09-20T10:02:11,5Z": dt.datetime(2026, 9, 20, 10, 2, 11, 500000, tzinfo=utc),
            "2026-09-20 10:02:11+01": dt.datetime(2026, 9, 20, 10, 2, 11, tzinfo=plus1),
            "20260920T100211,25-0530": dt.datetime(2026, 9, 20, 10, 2, 11, 250000, tzinfo=minus530),
            "2026-09-20T1002Z": dt.datetime(2026, 9, 20, 10, 2, tzinfo=utc),
        }
        for text, want in cases.items():
            with self.subTest(text):
                got = tm.parse_time(text)
                self.assertEqual(got, want)
                self.assertEqual(got.utcoffset(), want.utcoffset())
        p = self.events(dict(self.GOOD, timestamp="20260920T100211Z"),
                        dict(self.GOOD, id="e2", timestamp="2026-09-20T10:02:11+0100"))
        overall, *_ = self.run_import(p)
        self.assertEqual(overall["calls"], 2)
        self.assertNotIn(p, tm.importer.PROBLEMS)


class TestCodexAdapter(Base):
    """Built from the published source and labelled unverified."""

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, "codex-home")
        tm.ADAPTER_ROOTS["codex"] = [os.path.join(self.home, "sessions"),
                                     os.path.join(self.home, "archived_sessions")]
        self.expected = json.loads(slurp(os.path.join(FIXTURES, "codex", "expected.json")))

    def place(self, fixture, day="2026/09/24", uuid="0198f3c1-6d2a-7b41-9e05-3c8d5a27b110",
              where="sessions"):
        d = os.path.join(self.home, where, *day.split("/"))
        os.makedirs(d, exist_ok=True)
        stamp = day.replace("/", "-") + "T14-07-33"
        dest = os.path.join(d, f"rollout-{stamp}-{uuid}.jsonl")
        shutil.copy(os.path.join(FIXTURES, "codex", fixture), dest)
        return dest

    def test_every_generation_reads_as_the_source_says(self):
        """Every rollout generation, read as the source writes it."""
        for fx in self.expected["fixtures"]:
            if fx["file"].startswith("exec"):
                tm.codex.reset()
                path = os.path.join(FIXTURES, "codex", fx["file"])
                self.assertEqual(list(tm.codex.records(path)), [], fx["file"])
                continue
            with self.subTest(fixture=fx["file"]):
                tm.codex.reset()
                got = [ev for _, ev in tm.codex.records(os.path.join(FIXTURES, "codex", fx["file"]))]
                self.assertEqual(len(got), len(fx["expected_turns"]))
                for ev, want in zip(got, fx["expected_turns"]):
                    u = ev["_usage"]
                    self.assertEqual(u["input_tokens"], want["uncached_input_tokens"])
                    self.assertEqual(u["cache_read_input_tokens"], want["cached_input_tokens"])
                    self.assertEqual(u["cache_creation"]["ephemeral_5m_input_tokens"],
                                     want["cache_write_input_tokens"] or 0)
                    self.assertEqual(u["output_tokens"], want["output_tokens"])
                    self.assertEqual(u["output_tokens_details"]["thinking_tokens"],
                                     want["reasoning_output_tokens"])
                    self.assertEqual(ev["model"], want["model"])
                    self.assertEqual(ev["provider"], "openai")

    def test_repeated_and_empty_token_counts_are_not_counted(self):
        """token_count is re-sent on every rate-limit refresh, sometimes with info: null."""
        tm.codex.reset()
        got = list(tm.codex.records(os.path.join(FIXTURES, "codex", "gen3_turn_context.jsonl")))
        self.assertEqual(len(got), 3)
        self.assertEqual(len({k for k, _ in got}), 3)

    def test_fast_tier_is_carried_forward_from_settings(self):
        tm.codex.reset()
        got = [ev for _, ev in tm.codex.records(os.path.join(FIXTURES, "codex", "gen4_current_paginated.jsonl"))]
        self.assertEqual([ev["_usage"]["speed"] for ev in got], ["standard", "standard", "fast"])

    def test_web_searches_are_attached_to_the_next_response(self):
        tm.codex.reset()
        got = [ev for _, ev in tm.codex.records(os.path.join(FIXTURES, "codex", "gen4_current_paginated.jsonl"))]
        self.assertEqual([ev["_usage"]["server_tool_use"]["web_search_requests"] for ev in got], [0, 1, 0])

    def test_the_same_session_archived_counts_once(self):
        self.place("gen4_current_paginated.jsonl")
        self.place("gen4_current_paginated.jsonl", where="archived_sessions")
        overall, *_ = tm.collect(tm.transcripts(), ledger=False)
        self.assertEqual(overall["calls"], 3)

    def test_a_compressed_session_splits_into_lines_as_a_plain_one_does(self):
        """Decompressed text was split with str.splitlines(), which also
        splits at a raw U+2028 inside a JSON string, so a turn_context line
        holding one was lost and its calls were priced as gpt-5."""
        from unittest import mock
        lines = slurp(os.path.join(FIXTURES, "codex", "gen3_turn_context.jsonl")).splitlines()
        for i, line in enumerate(lines):
            obj = json.loads(line)
            if obj["type"] == "turn_context":
                obj["payload"]["user_instructions"] = "first line second line"
                lines[i] = json.dumps(obj, ensure_ascii=False)
        plain = os.path.join(self.tmp, "rollout-2026-09-24T14-07-33-plain.jsonl")
        with open(plain, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        compressed = plain.replace(".jsonl", "-zst.jsonl.zst")
        shutil.copy(plain, compressed)
        with mock.patch.object(tm.codex, "_decoder",
                               return_value=lambda path: io.BytesIO(slurp(path, mode="rb"))):
            got = [ev["model"] for _, ev in tm.codex.records(compressed)]
        self.assertEqual(got, [ev["model"] for _, ev in tm.codex.records(plain)])
        self.assertEqual(got, ["gpt-5.2-codex", "gpt-5.2-codex", "gpt-5.3-codex"])


class TestCodexIncompleteResponses(Base):
    """Codex at a098129: an incomplete response adds its usage to the running
    total while the next token_count still names the previous response."""

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, "codex-home")
        tm.ADAPTER_ROOTS["codex"] = [os.path.join(self.home, "sessions"),
                                     os.path.join(self.home, "archived_sessions")]
        tm._ONLY[:] = ["codex"]
        self.expected = json.loads(slurp(os.path.join(FIXTURES, "codex", "gen5_expected.json")))

    def place(self, where="sessions"):
        d = os.path.join(self.home, where, "2026", "10", "28")
        os.makedirs(d, exist_ok=True)
        dest = os.path.join(d, "rollout-2026-10-28T09-12-04-0199a2e4-3b7c-7d10-8f21-6a4c9e0b5d32.jsonl")
        shutil.copy(os.path.join(FIXTURES, "codex", _CODEX_FIXTURE), dest)
        return dest

    def test_an_incomplete_response_is_counted_as_itself(self):
        """After an incomplete response, token_count's last_token_usage is the response before it:
        the reader counted that earlier response twice and never the incomplete one."""
        got = [ev for _, ev in _codex_calls(os.path.join(FIXTURES, "codex", _CODEX_FIXTURE))]
        want = self.expected["expected_turns"]
        self.assertEqual(len(got), len(want))
        for ev, w in zip(got, want):
            u = ev["_usage"]
            self.assertEqual(u["input_tokens"], w["uncached_input_tokens"], w["line"])
            self.assertEqual(u["cache_read_input_tokens"], w["cached_input_tokens"], w["line"])
            self.assertEqual(u["cache_creation"]["ephemeral_5m_input_tokens"],
                             w["cache_write_input_tokens"], w["line"])
            self.assertEqual(u["output_tokens"], w["output_tokens"], w["line"])
            self.assertEqual(u["output_tokens_details"]["thinking_tokens"],
                             w["reasoning_output_tokens"], w["line"])
            self.assertEqual(ev["model"], w["model"], w["line"])
            self.assertEqual(ev["provider"], "openai")
            self.assertEqual(u["speed"], "standard")

    def test_the_calls_add_up_to_the_running_total(self):
        """Per-call figures that do not add up to Codex's own running total
        mean a call was dropped or counted twice."""
        got = [ev["_usage"] for _, ev in _codex_calls(os.path.join(FIXTURES, "codex", _CODEX_FIXTURE))]
        total = self.expected["expected_session_totals"]
        written = sum(u["cache_creation"]["ephemeral_5m_input_tokens"] for u in got)
        read = sum(u["cache_read_input_tokens"] for u in got)
        self.assertEqual(sum(u["input_tokens"] for u in got) + read + written,
                         total["input_tokens_raw"])
        self.assertEqual(read, total["cached_input_tokens"])
        self.assertEqual(written, total["cache_write_input_tokens"])
        self.assertEqual(sum(u["output_tokens"] for u in got), total["output_tokens"])
        self.assertEqual(sum(u["output_tokens_details"]["thinking_tokens"] for u in got),
                         total["reasoning_output_tokens"])

    def test_two_identical_responses_are_both_counted(self):
        """A last_token_usage equal to the one before is also what two identical responses look
        like; the incomplete-response rule must not turn the second into anything but itself."""
        u = {"input_tokens": 1000, "cached_input_tokens": 0, "cache_write_input_tokens": 0,
             "output_tokens": 50, "reasoning_output_tokens": 0, "total_tokens": 1050}
        double = {k: v * 2 for k, v in u.items()}
        lines = [
            {"timestamp": "2026-10-28T10:00:00.000Z", "type": "session_meta",
             "payload": {"id": "t1", "session_id": "t1", "cwd": "/Users/example/code/demo"}},
            {"timestamp": "2026-10-28T10:00:00.100Z", "type": "turn_context",
             "payload": {"cwd": "/Users/example/code/demo", "model": "gpt-6.1-sol"}},
            {"timestamp": "2026-10-28T10:00:05.000Z", "type": "event_msg",
             "payload": {"type": "token_count", "info": {"total_token_usage": u, "last_token_usage": u}}},
            {"timestamp": "2026-10-28T10:00:09.000Z", "type": "event_msg",
             "payload": {"type": "token_count", "info": {"total_token_usage": double, "last_token_usage": u}}},
        ]
        path = os.path.join(self.tmp, "rollout-2026-10-28T10-00-00-t1.jsonl")
        with open(path, "w") as f:
            f.write("\n".join(json.dumps(o) for o in lines) + "\n")
        got = [ev["_usage"] for _, ev in _codex_calls(path)]
        self.assertEqual([g["input_tokens"] for g in got], [1000, 1000])

    def write_session(self, lines):
        path = os.path.join(self.tmp, "rollout-2026-10-28T10-00-00-t1.jsonl")
        with open(path, "w") as f:
            f.write("\n".join(json.dumps(o) for o in lines) + "\n")
        return path

    def test_a_forked_threads_first_call_incomplete_is_not_its_parents(self):
        """A forked or sub-agent thread starts from its parent's figures without its parent's
        lines; if its first response is incomplete, last_token_usage is the parent's last response,
        which the reader counted again in place of the incomplete one."""
        parent_total = _codex_usage(50000, cached=40000, out=900)
        parent_last = _codex_usage(9000, out=300)
        mine = _codex_usage(7000, cached=6000, out=0)
        total = {k: parent_total[k] + mine[k] for k in mine}
        path = self.write_session(_codex_session(_codex_record(mine), _codex_count(total, parent_last),
                                         meta={"forked_from_id": "t0"}))
        got = [ev["_usage"] for _, ev in _codex_calls(path)]
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["cache_read_input_tokens"], 6000)
        self.assertEqual(got[0]["input_tokens"], 1000)


class TestGeminiCliAdapter(Base):
    """Built from the published source and labelled unverified."""

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, "gemini-home")
        shutil.copytree(os.path.join(FIXTURES, "gemini-cli", "home"), self.home)
        tm.ADAPTER_ROOTS["gemini-cli"] = [os.path.join(self.home, ".gemini", "tmp")]
        self.expected = json.loads(slurp(os.path.join(FIXTURES, "gemini-cli", "expected.json")))
        tm._ONLY[:] = ["gemini-cli"]

    def test_a_legacy_json_copy_of_the_same_session_counts_once(self):
        chats = os.path.join(self.home, ".gemini", "tmp", "demo", "chats")
        src = os.path.join(chats, "session-2026-09-26T09-12-3f9c1a2b.jsonl")
        lines = [json.loads(l) for l in slurp(src).splitlines() if l.strip()]
        doc = {"sessionId": lines[0]["sessionId"], "projectHash": lines[0]["projectHash"],
               "messages": [l for l in lines[1:] if "id" in l]}
        with open(os.path.join(chats, "session-2026-09-26T09-12-3f9c1a2b.json"), "w") as f:
            json.dump(doc, f)
        overall, *_ = tm.collect(tm.transcripts(), ledger=False)
        self.assertEqual(overall["calls"], 3)


class TestGeminiCliRecheck6814e00(Base):
    """Gemini CLI session files as 6814e00 writes them."""

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, "gemini-home")
        shutil.copytree(os.path.join(_GEMINI_HERE, "home"), self.home)
        self.root = os.path.join(self.home, ".gemini", "tmp")
        self.chats = os.path.join(self.root, "demo2", "chats")
        tm.ADAPTER_ROOTS[gemini_cli.NAME] = [self.root]
        tm._ONLY[:] = [gemini_cli.NAME]
        self.expected = json.loads(slurp(os.path.join(_GEMINI_HERE, "expected.json")))

    def _calls(self):
        """Every record the reader yields, last copy of each key kept."""
        got = {}
        for path in gemini_cli.files([self.root]):
            for key, ev in gemini_cli.records(path):
                got[key] = (path, ev)
        return got

    def test_each_call_reads_as_the_source_says(self):
        """Guards the per-call translation of a 6814e00 message: uncached input is input minus
        cached plus tool, output adds thoughts, and the model, time and folder are the ones the
        file records."""
        got = self._calls()
        self.assertEqual(sorted(got), sorted(c["key"] for c in self.expected["calls"]))
        for c in self.expected["calls"]:
            with self.subTest(key=c["key"]):
                path, ev = got[c["key"]]
                self.assertEqual(os.path.relpath(path, self.chats), c["file"])
                u = ev["_usage"]
                self.assertEqual((ev["model"], ev["provider"], ev["project"]),
                                 (c["model"], "google", self.expected["project"]))
                self.assertEqual(ev["when"], parse_time(c["timestamp"]))
                self.assertEqual((u["input_tokens"], u["cache_read_input_tokens"], u["output_tokens"],
                                  u["output_tokens_details"]["thinking_tokens"]),
                                 (c["input"], c["cache_read"], c["output"], c["thinking"]))
                self.assertEqual(sum(u["cache_creation"].values()), 0)

    def test_engine_totals_equal_the_per_call_figures(self):
        """Guards against a message counted twice through the engine: one
        call is written three times (first with tokens, then with tool calls,
        then inside a legacy $set checkpoint), another twice."""
        overall, groups, *_ = tm.collect(tm.transcripts(), ledger=False)
        t = self.expected["totals"]
        self.assertEqual(overall["calls"], t["calls"])
        self.assertEqual(overall["tokens"]["input"], t["input"])
        self.assertEqual(overall["tokens"]["cache_read"], t["cache_read"])
        self.assertEqual(overall["tokens"]["output"], t["output"])
        self.assertEqual(overall["tokens"]["thinking"], t["thinking"])
        self.assertEqual(set(groups["project"]), {self.expected["project"]})
        self.assertEqual(set(groups["provider"]), {"google"})
        got = json.loads(cli("--json", "--no-ledger"))
        self.assertEqual(got["calls"], t["calls"])

    def test_a_removed_or_rewound_call_still_counts(self):
        """Guards against dropping a call because a later $patch removeIds or
        $rewindTo took it out of the conversation: the API call was made and
        billed, and rewinding changes the conversation, not the invoice."""
        removed = [c["key"] for c in self.expected["calls"] if c.get("removed_by_patch")]
        self.assertEqual(len(removed), 1)
        self.assertIn(removed[0], self._calls())


_GEMINI_SESSION = os.path.join("demo", "chats", "session-2026-09-26T09-12-3f9c1a2b.jsonl")


def _gemini_home(home, runtime=".gemini"):
    """A Gemini CLI home folder holding the fixture session, with its runtime
    folder (.gemini, or .cache/.gemini under the macOS sandbox) inside it."""
    target = os.path.join(home, runtime)
    shutil.copytree(os.path.join(FIXTURES, "gemini-cli", "home", ".gemini"), target)
    return os.path.join(target, "tmp", _GEMINI_SESSION)


class TestGeminiCliHome(Base):
    """Where the Gemini CLI reader looks: GEMINI_CLI_HOME stands in for the
    home folder (packages/core/src/utils/paths.ts:22-28 at google-gemini/
    gemini-cli 6814e00, read 2 November 2026)."""

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, "user")
        os.makedirs(self.home)

    def found(self, **env):
        env.setdefault("HOME", self.home)
        env.setdefault("USERPROFILE", self.home)  # what ~ means on Windows
        with unittest.mock.patch.dict(os.environ, env):
            return gemini_cli.files(gemini_cli.default_roots())

    def test_gemini_cli_home_is_read(self):
        """The reader only looked in ~/.gemini/tmp and never read GEMINI_CLI_HOME, so every session
        of a Gemini CLI run with that variable set (a shared machine, a CI job) was missed and its
        cost reported as nothing."""
        moved = os.path.join(self.tmp, "job-123")
        path = _gemini_home(moved)
        self.assertEqual(self.found(GEMINI_CLI_HOME=moved), [path])


class TestOpenCodeAdapter(Base):
    """Built from the published source and labelled unverified."""

    def setUp(self):
        super().setUp()
        import sqlite3
        root = os.path.join(self.tmp, "opencode-data", "opencode")
        os.makedirs(root)
        con = sqlite3.connect(os.path.join(root, "opencode.db"))
        con.executescript(slurp(os.path.join(FIXTURES, "opencode", "build_db.sql")))
        con.commit()
        con.close()
        tm.ADAPTER_ROOTS["opencode"] = [root]
        tm._ONLY[:] = ["opencode"]
        self.expected = json.loads(slurp(os.path.join(FIXTURES, "opencode", "expected.json")))

    def test_multi_step_turns_are_counted_step_by_step(self):
        """The v1 message row holds only its last step's tokens; ccusage's mistake."""
        overall, groups, *_ = tm.collect(tm.transcripts(), ledger=False)
        v1 = groups["session"]["ses_v1demo0001"]
        cross = self.expected["cross_check"]["ses_v1demo0001"]
        self.assertEqual(v1["calls"], 2)
        self.assertEqual(v1["tokens"]["input"], cross["tokens_input"])
        self.assertEqual(v1["tokens"]["cache_write"], cross["tokens_cache_write"])


class TestOpenCodeAt8bca532(Base):
    """The OpenCode reader against the database layout of 8bca532."""

    def setUp(self):
        super().setUp()
        self.root = os.path.join(self.tmp, "opencode-data", "opencode")
        os.makedirs(self.root)
        self.db = os.path.join(self.root, "opencode.db")
        con = sqlite3.connect(self.db)
        con.executescript(slurp(os.path.join(_OPENCODE_HERE, "build_db.sql")))
        con.commit()
        con.close()
        tm.ADAPTER_ROOTS[opencode.NAME] = [self.root]
        tm._ONLY[:] = [opencode.NAME]
        self.expected = json.loads(slurp(os.path.join(_OPENCODE_HERE, "expected.json")))

    def records(self):
        return dict(opencode.records(self.db))

    def test_every_call_matches_its_per_call_figures(self):
        """Any drift between the reader and OpenCode's 8bca532 layout shows
        here as a call missing, extra, or with the wrong counts or folder."""
        got = self.records()
        self.assertEqual(sorted(got), sorted(c["key"] for c in self.expected["calls"]))
        for c in self.expected["calls"]:
            with self.subTest(key=c["key"]):
                ev = got[c["key"]]
                u = ev["_usage"]
                self.assertEqual(ev["model"], c["model"])
                self.assertEqual(ev["provider"], c["provider"])
                self.assertEqual(ev["session"], c["session"])
                self.assertEqual(ev["cwd"], c["cwd"])
                self.assertEqual(ev["when"], dt.datetime.fromtimestamp(c["timestamp_ms"] / 1000,
                                                                       tz=dt.timezone.utc))
                self.assertEqual(u["input_tokens"], c["uncached_input"])
                self.assertEqual(u["cache_read_input_tokens"], c["cache_read"])
                self.assertEqual(u["cache_creation"]["ephemeral_5m_input_tokens"], c["cache_write"])
                self.assertEqual(u["output_tokens"], c["output"] + c["reasoning"])

    def test_a_v1_turn_copied_on_upgrade_counts_once(self):
        """The upgrade copies each v1 assistant message into session_message
        under its own id with its last step's tokens; read beside the v1
        step-finish rows, every upgraded turn was counted once more."""
        got = self.records()
        self.assertNotIn("opencode:msg_v1asst0101", sorted(got))
        v1 = [k for k, ev in got.items() if ev["session"] == "ses_v1keep0001"]
        self.assertEqual(sorted(v1), ["opencode:prt_v1step0101", "opencode:prt_v1step0102"])

    def test_claude_agent_calls_are_left_to_claude_code(self):
        """The claude-agent provider runs the user's claude binary, which saves each call in Claude
        Code's own log; counting OpenCode's row too priced every such call twice."""
        got = self.records()
        self.assertNotIn("opencode:msg_v2cla0001", sorted(got))
        self.assertFalse([ev for ev in got.values() if ev["session"] == "ses_v2claude001"])

    def next_db(self):
        path = os.path.join(self.root, "opencode-next.db")
        con = sqlite3.connect(path)
        con.executescript(slurp(os.path.join(_OPENCODE_HERE, "next_db.sql")))
        con.commit()
        con.close()
        return path

    def test_a_fork_in_opencode_next_does_not_count_its_parents_calls(self):
        """opencode-next.db keeps its v2 sessions, fork_session_id included, in a table named
        session; a reader that looked for forks only in session_v2 counted the fork's copy of its
        parent's call from that file, once more than the parent's own row."""
        got = dict(opencode.records(self.next_db()))
        self.assertEqual(sorted(got), ["opencode:msg_v2fork0001", "opencode:msg_v2nat0001",
                                       "opencode:msg_v2nat0002"])
        self.assertEqual(got["opencode:msg_v2fork0001"]["cwd"], "/Users/example/code/widget")


class TestKimiCodeAdapter(Base):
    """Kimi Code session files as a2afdbc writes them."""

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, "kimi-home")
        shutil.copytree(os.path.join(_KIMI_HERE, "home"), self.home)
        self.root = os.path.join(self.home, ".kimi-code", "sessions")
        tm.ADAPTER_ROOTS[kimi_code.NAME] = [self.root]
        tm._ONLY[:] = [kimi_code.NAME]
        kimi_code.reset()
        self.expected = json.loads(slurp(os.path.join(_KIMI_HERE, "expected.json")))

    def _wire(self, session, agent="main"):
        return os.path.join(self.root, _KIMI_WS, session, "agents", agent, "wire.jsonl")

    def _calls(self):
        """Every record the reader yields, by key, with how often it was seen."""
        got, seen = {}, {}
        for path in kimi_code.files([self.root]):
            for key, ev in kimi_code.records(path):
                got.setdefault(key, ev)
                seen[key] = seen.get(key, 0) + 1
        return got, seen

    def test_each_call_reads_as_the_source_says(self):
        """Guards the per-call translation of a usage.record: inputOther is uncached input as it
        stands, inputCacheCreation a 5-minute write, the model is the one on the llm.request (not
        the alias usage.record names), and the time, folder, session and subagent flag are the ones
        the files record."""
        got, _ = self._calls()
        self.assertEqual(sorted(got), sorted(c["dedup_key"] for c in self.expected["calls"]))
        for c in self.expected["calls"]:
            with self.subTest(key=c["dedup_key"]):
                ev = got[c["dedup_key"]]
                u = ev["_usage"]
                self.assertEqual((ev["model"], ev["provider"], ev["project"], ev["cwd"],
                                  ev["session"], ev["sidechain"], ev["source"]),
                                 (c["model"], c["provider"], c["cwd"], c["cwd"],
                                  c["session_id"], c["sidechain"], kimi_code.NAME))
                self.assertEqual(ev["when"], dt.datetime.fromtimestamp(c["time_ms"] / 1000,
                                                                       tz=dt.timezone.utc))
                self.assertEqual((u["input_tokens"], u["cache_read_input_tokens"],
                                  u["cache_creation"]["ephemeral_5m_input_tokens"],
                                  u["cache_creation"]["ephemeral_1h_input_tokens"],
                                  u["output_tokens"], u["output_tokens_details"]["thinking_tokens"]),
                                 (c["uncached_input"], c["cache_read"], c["cache_write_5m"], 0,
                                  c["output"], 0))

    def test_engine_totals_equal_the_per_call_figures(self):
        """Guards against a call counted twice through the engine: the first
        call's usage.record is written twice, and the forked session repeats
        the first turn of the session it forked, times and all."""
        overall, groups, *_ = tm.collect(tm.transcripts(), ledger=False)
        t = self.expected["totals"]
        self.assertEqual(overall["calls"], t["calls"])
        self.assertEqual(overall["tokens"]["input"], t["uncached_input"])
        self.assertEqual(overall["tokens"]["cache_read"], t["cache_read"])
        self.assertEqual(overall["tokens"]["cache_write"], t["cache_write_5m"])
        self.assertEqual(overall["tokens"]["output"], t["output"])
        self.assertEqual(set(groups["project"]), {"/Users/example/code/demo"})
        self.assertEqual(set(groups["session"]), {_KIMI_A, _KIMI_B})
        self.assertEqual(set(groups["provider"]), {"moonshot", "anthropic"})
        got = json.loads(cli("--json", "--no-ledger"))
        self.assertEqual(got["calls"], t["calls"])

    def test_a_duplicated_line_and_a_fork_count_once(self):
        """Guards against de-duplication by line, and against a repeated line being reported as a
        call with no model (its request is already used): a line is repeated, and a fork copies
        every record of the session it forks, so the same call is seen four times."""
        _, seen = self._calls()
        first = self.expected["calls"][0]["dedup_key"]
        self.assertEqual(seen[first], 4)
        fork_keys = {k for k, _ in kimi_code.records(self._wire(_KIMI_B))}
        self.assertEqual(len(fork_keys), 3)
        self.assertEqual(len(fork_keys & {k for k, _ in kimi_code.records(self._wire(_KIMI_A))}), 2)

    def test_calls_that_cannot_be_counted_exactly_are_left_out_and_reported(self):
        """Guards against a guessed model, an understated output or cached input priced as
        uncached: a usage.record with no llm.request for its alias has no model, a call over
        Google's protocol is recorded without its thinking tokens, and a DeepSeek model over the
        OpenAI protocol has its cache hits in a field Kimi Code does not read."""
        got, _ = self._calls()
        left = self.expected["not_counted"]
        for key in left["no_model"] + left["no_thinking"] + left["cache_unread"]:
            self.assertNotIn(key, got)
        self.assertEqual(kimi_code._STATE["no_model"], set(left["no_model"]))
        self.assertEqual(kimi_code._STATE["no_thinking"], set(left["no_thinking"]))
        self.assertEqual(kimi_code._STATE["cache_unread"], set(left["cache_unread"]))
        notes = kimi_code.notes()
        self.assertEqual(len(notes), 3)
        self.assertIn("1 Kimi Code call had no model recorded", notes[0])
        self.assertIn("1 Kimi Code call over the OpenAI protocol", notes[1])
        self.assertIn("Gemini", notes[2])
        kimi_code.reset()
        self.assertEqual(kimi_code.notes(), [])

    def _write(self, lines):
        path = os.path.join(self.root, _KIMI_WS, "session_c", "agents", "main", "wire.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(json.dumps(l) for l in lines) + "\n")
        return path

    @staticmethod
    def _req(model, kind, at, alias="kimi-code/k3", protocol="openai"):
        return {"type": "llm.request", "agentId": "main", "kind": kind, "provider": protocol,
                "model": model, "modelAlias": alias, "toolSelect": False,
                "systemPromptHash": "sp_1", "toolsHash": "th_1", "messageCount": 2, "time": at}

    @staticmethod
    def _use(other, scope, at, alias="kimi-code/k3"):
        return {"type": "usage.record", "agentId": "main", "model": alias,
                "usage": {"inputOther": other, "output": 10, "inputCacheRead": 0,
                          "inputCacheCreation": 0}, "usageScope": scope, "time": at}

    def test_the_openai_protocol_counts_only_families_whose_cache_it_reads(self):
        """Guards against cached input priced as uncached: over the OpenAI protocol Kimi Code reads
        only cached_tokens and prompt_tokens_details.cached_tokens, Moonshot's and OpenAI's fields,
        so another family's call over it is left out, while over the Anthropic protocol any family
        is counted."""
        lines, t = [], 1793354400000
        for i, (model, protocol) in enumerate((("kimi-k3", "openai"), ("gpt-5.5", "openai"),
                                               ("deepseek-v4", "openai"), ("glm-5", "openai"),
                                               ("deepseek-v4", "anthropic"))):
            lines += [self._req(model, "loop", t + 2 * i, protocol=protocol),
                      self._use(100 + i, "turn", t + 2 * i + 1)]
        got = [ev["model"] for _, ev in kimi_code.records(self._write(lines))]
        self.assertEqual(got, ["kimi-k3", "gpt-5.5", "deepseek-v4"])
        self.assertEqual(len(kimi_code._STATE["cache_unread"]), 2)

    def test_the_provider_comes_from_the_models_family(self):
        """Guards against pricing by protocol: llm.request's provider is the wire protocol, and
        Kimi's own models go over the OpenAI one, which would price k3 from OpenAI's table."""
        for model, want in (("k3", "moonshot"), ("kimi-for-coding", "moonshot"),
                            ("kimi-k2.6", "moonshot"), ("claude-sonnet-4-6", "anthropic"),
                            ("gpt-5.5", "openai"), ("o4-mini", "openai"),
                            ("gemini-3-pro-preview", "google"), ("deepseek-v4", "deepseek"),
                            ("grok-5", "xai"), ("glm-5", "zai"), ("devstral-2", "mistral"),
                            ("qwen3-coder-plus", "unknown"), ("kestrel", "unknown")):
            with self.subTest(model=model):
                self.assertEqual(kimi_code.provider_for(model), want)


class TestDeepSeekHarnessAdapter(Base):
    """Built from the published source and labelled unverified."""

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, "dsh-home")
        shutil.copytree(os.path.join(_DSH_HERE, "dsh-home"), self.home)
        self.root = os.path.join(self.home, "sessions")
        tm.ADAPTER_ROOTS[deepseek_harness.NAME] = [self.root]
        tm._ONLY[:] = [deepseek_harness.NAME]
        self.expected = json.loads(slurp(os.path.join(_DSH_HERE, "expected.json")))

    def session_file(self, project, sid, name="session.v4.jsonl"):
        return os.path.join(self.root, project, sid, name)

    def read_all(self, paths=None):
        deepseek_harness.reset()
        out = []
        for path in paths or deepseek_harness.files([self.root]):
            out.extend(deepseek_harness.records(path))
        return out

    def test_reads_as_the_source_says(self):
        """The whole tree through the engine: eight calls, each counted once,
        with input uncached, cache reads and writes apart, and output whole."""
        overall, groups, *_ = tm.collect(tm.transcripts(), ledger=False)
        t = self.expected["totals"]
        self.assertEqual(overall["calls"], t["calls"])
        self.assertEqual(overall["tokens"]["input"], t["uncached_input"])
        self.assertEqual(overall["tokens"]["cache_read"], t["cache_read"])
        self.assertEqual(overall["tokens"]["cache_write"], t["cache_write"])
        self.assertEqual(overall["tokens"]["output"], t["output"])
        self.assertEqual(set(groups["provider"]), {"deepseek", "anthropic", "openai"})
        self.assertEqual(set(groups["project"]), {"/Users/example/code/demo", "/Users/example/code/api"})

    def test_every_call_as_expected(self):
        """Each call's model, route, time, folder and counts, against the per-call figures in
        expected.json."""
        got = {}
        for key, ev in self.read_all():
            got.setdefault(key, ev)
        self.assertEqual(set(got), {c["key"] for c in self.expected["calls"]})
        for c in self.expected["calls"]:
            with self.subTest(key=c["key"]):
                ev = got[c["key"]]
                self.assertEqual(ev["model"], c["model"])
                self.assertEqual(ev["provider"], c["provider"])
                self.assertEqual(ev["session"], c["session_id"])
                self.assertEqual(ev["project"], c["project"])
                self.assertEqual(ev["cwd"], c["cwd"])
                self.assertEqual(ev["when"], dt.datetime.fromtimestamp(c["time_ms"] / 1000,
                                                                       tz=dt.timezone.utc))
                self.assertEqual(ev["source"], "deepseek-harness")
                self.assertEqual(ev["_usage"], usage(inp=c["uncached_input"], read=c["cache_read"],
                                                     w5=c["cache_write"], out=c["output"],
                                                     think=c["reasoning"], speed="standard"))

    def test_priced_per_call_at_peak_and_off_peak(self):
        """DeepSeek charges half outside 01:00 to 04:00 and 06:00 to 10:00 UTC on weekdays."""
        overall, *_ = tm.collect(tm.transcripts(), ledger=False)
        want = 0.0
        for c in self.expected["calls"]:
            u = usage(inp=c["uncached_input"], read=c["cache_read"], w5=c["cache_write"],
                      out=c["output"], think=c["reasoning"])
            when = dt.datetime.fromtimestamp(c["time_ms"] / 1000, tz=dt.timezone.utc)
            want += cost_of(tm.price_record(c["model"], u, provider=c["provider"], when=when))
        self.assertAlmostEqual(overall["total"], want, places=12)
        flash = [c for c in self.expected["calls"] if c["model"] == "deepseek-flash"
                 and c["timestamp"].startswith("2026-09-30T10:00")][0]
        u = usage(inp=flash["uncached_input"], read=flash["cache_read"], out=flash["output"])
        at = dt.datetime.fromtimestamp(flash["time_ms"] / 1000, tz=dt.timezone.utc)
        off = cost_of(tm.price_record("deepseek-flash", u, provider="deepseek", when=at))
        peak = cost_of(tm.price_record("deepseek-flash", u, provider="deepseek",
                                       when=at - dt.timedelta(minutes=1)))
        self.assertAlmostEqual(off, peak / 2, places=12)

    def test_only_the_highest_generation_is_read(self):
        """Opening an older session writes a migrated successor and keeps the
        predecessor beside it. Reading both read the same session twice."""
        found = deepseek_harness.files([self.root])
        folder = os.path.join(self.root, _DSH_DEMO, _DSH_S1)
        self.assertIn(os.path.join(folder, "session.v4.jsonl"), found)
        self.assertNotIn(os.path.join(folder, "session.v3.jsonl"), found)
        os.remove(os.path.join(folder, "session.v4.jsonl"))
        self.assertIn(os.path.join(folder, "session.v3.jsonl"), deepseek_harness.files([self.root]))
        # A temporary migration file is not a generation.
        open(os.path.join(folder, "session.v5.jsonl.tmp-123"), "w").close()
        self.assertIn(os.path.join(folder, "session.v3.jsonl"), deepseek_harness.files([self.root]))

    def test_a_fork_counts_its_inherited_calls_once(self):
        """A subagent child starts with a byte copy of its parent's history up to a tagged
        session/end-seed."""
        child = self.read_all([self.session_file(_DSH_DEMO, _DSH_S3)])
        self.assertEqual(len(child), 3)
        own = [ev for _, ev in child if ev["sidechain"]]
        self.assertEqual([ev["model"] for ev in own], ["deepseek-flash"])
        self.assertEqual(sum(1 for _, ev in child if not ev["sidechain"]), 2)
        overall, groups, *_ = tm.collect(tm.transcripts(), ledger=False)
        self.assertEqual(overall["calls"], self.expected["totals"]["calls"])
        self.assertEqual(groups["session"][_DSH_S3]["calls"], 1)
        self.assertEqual(groups["session"][_DSH_S1]["calls"], 4)

    def test_a_cache_write_on_another_route_is_not_counted(self):
        """pi-ai writes one-hour cache entries when a profile asks for long retention, and the log
        does not say which a write was."""
        keys = {k for k, _ in self.read_all([self.session_file(_DSH_API, _DSH_S2)])}
        self.assertNotIn("deepseek-harness:9c4f1d2e-7a3b-4e5c-8d6f-1a2b3c4d5e07", keys)
        self.assertEqual(deepseek_harness._STATE["lifetime_unknown"],
                         {"deepseek-harness:9c4f1d2e-7a3b-4e5c-8d6f-1a2b3c4d5e07"})
        path = self.session_file(_DSH_DEMO, _DSH_S1)
        text = slurp(path).replace('"cacheReadTokens":9344,', '"cacheReadTokens":9344,"cacheWriteTokens":64,')
        with open(path, "w") as f:
            f.write(text)
        rows = dict(self.read_all([path]))
        written = rows["deepseek-harness:9c4f1d2e-7a3b-4e5c-8d6f-1a2b3c4d5e02"]["_usage"]["cache_creation"]
        self.assertEqual(written["ephemeral_5m_input_tokens"], 64)
        self.assertEqual(deepseek_harness._STATE["lifetime_unknown"], set())

    def compress(self, frames_of, cut=0):
        """The v4 session as the harness compresses it: one frame for the
        header, then one per append batch."""
        raw = slurp(self.session_file(_DSH_DEMO, _DSH_S1), mode="rb").split(b"\n")
        lines = [l + b"\n" for l in raw if l.strip()][:-1]          # drop the torn line
        frames = [lines[:1]] + [lines[i:i + frames_of] for i in range(1, len(lines), frames_of)]
        parts = [zstd_compress(b"".join(f)) for f in frames]
        if parts[0] is None:
            self.skipTest("no zstd encoder on this machine")
        data = b"".join(parts)
        if cut:
            data = data[:-cut]
        folder = os.path.join(self.root, _DSH_DEMO, _DSH_S1)
        for name in os.listdir(folder):
            os.remove(os.path.join(folder, name))
        path = os.path.join(folder, "session.v4.jsonl.zstd")
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_a_compressed_session_is_read_across_every_frame(self):
        """The harness writes one Zstandard frame per append."""
        path = self.compress(frames_of=3)
        rows = self.read_all([path])
        self.assertEqual(len({k for k, _ in rows}), 4)
        self.assertEqual(deepseek_harness.files([self.root], project="/Users/example/code/demo"),
                         sorted([path, self.session_file(_DSH_DEMO, _DSH_S3)]))
        overall, *_ = tm.collect(tm.transcripts(), ledger=False)
        self.assertEqual(overall["calls"], self.expected["totals"]["calls"])


class TestGrokBuildAdapter(Base):
    """Grok Build's log and session files as grok 1.0.122 writes them, with invented content."""

    A, B, C = (f"01a00000-0000-7000-8000-00000000000{x}" for x in "abc")

    def setUp(self):
        super().setUp()
        shutil.copytree(os.path.join(FIXTURES, "grok-build", "home"), os.path.join(self.tmp, "grok"))
        tm.ADAPTER_ROOTS[grok_build.NAME] = [os.path.join(self.tmp, "grok", ".grok", "logs")]
        tm._ONLY[:] = [grok_build.NAME]

    def test_each_call_is_read_and_priced_by_itself(self):
        """Guards against cached input or reasoning counted twice, a turn's calls added up before
        the 200K rule is applied, a call priced as the model picked while it was running, the fast
        variant at the standard rate, and a call lost once Grok trims the line naming its model."""
        got = {(ev["session"], ev["when"].strftime("%M:%S")): ev
               for ev in tm.iter_events(tm.transcripts(), ledger=False)}
        want = {(self.A, "00:05"): ("grok-4.7", 8000, 4000, 500, 0.021),
                (self.A, "00:20"): ("grok-4.7", 30000, 180000, 1000, 0.312),
                (self.B, "05:10"): ("grok-4.6", 4000, 1000, 100, 0.0091),
                (self.B, "05:20"): ("grok-4.7", 1000, 5000, 200, 0.0114)}
        self.assertEqual(set(got), set(want))
        for key, (model, fresh, cached, out, dollars) in want.items():
            with self.subTest(call=key):
                c = got[key]["cost"]
                self.assertEqual((got[key]["model"], got[key]["provider"], got[key]["project"]),
                                 (model, "xai", "/Users/example/code/demo"))
                self.assertEqual((c["_tokens"]["input"], c["_tokens"]["cache_read"],
                                  c["_tokens"]["output"]), (fresh, cached, out))
                self.assertAlmostEqual(cost_of(c), dollars, places=12)

    def test_a_call_that_cannot_be_priced_exactly_is_reported(self):
        """Guards against a call with no model, or to another maker's, being guessed at or dropped
        in silence."""
        said = " ".join(n["text"] for n in json.loads(cli("--json", "--no-ledger"))["notes"])
        self.assertIn("1 Grok Build call had no model recorded before it and was not counted", said)
        self.assertIn("1 Grok Build call to a model that is not Grok was not counted", said)


class TestHermesAgentAdapter(Base):
    """Hermes Agent's logs and database as version 1.0.6 writes them, with invented content."""

    A, B, C, D = ("20261230_100000_aaaaaa", "20261230_110000_bbbbbb", "20261230_120000_cccccc",
                  "20261230_130000_dddddd")

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, "hermes")
        shutil.copytree(os.path.join(FIXTURES, "hermes-agent", "home"), self.home)
        tm.ADAPTER_ROOTS[hermes_agent.NAME] = [self.home]
        tm._ONLY[:] = [hermes_agent.NAME]
        self.database(self.B, "5m", "11:00:25")

    def database(self, session, asked, sent):
        """state.db, with the lifetime and local time of one session's latest request."""
        clock = {"route": ["anthropic", "https://api.anthropic.com", "claude-sonnet-5-5"], "requested_ttl": asked,
                 "sent_at": parse_time(f"2026-12-30T{sent}", local=True).timestamp()}
        path = os.path.join(self.home, "state.db")
        if os.path.exists(path):
            os.remove(path)
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE sessions (id TEXT PRIMARY KEY, cwd TEXT, prompt_cache_clock TEXT)")
        con.execute("INSERT INTO sessions VALUES (?, '/Users/example/code/demo', NULL)", (self.A,))
        con.execute("INSERT INTO sessions VALUES (?, NULL, ?)", (session, json.dumps(clock)))
        con.commit()
        con.close()

    def calls(self):
        return {(ev["session"], ev["when"].astimezone().strftime("%H:%M:%S")): ev
                for ev in tm.iter_events(tm.transcripts(), ledger=False)}

    def test_each_call_is_read_and_priced_by_itself(self):
        """Guards against cached or written tokens counted twice (in= holds both), the long prompt
        rate missed or given to a total, a rotated log or a profile's left unread, a line quoted in
        another record counted, a provider with a space in its name dropped, and a profile's name
        shown as a project."""
        demo = "/Users/example/code/demo"
        want = {(self.A, "10:00:05"): ("grok-4.7", demo, 8000, 0, 4000, 500, 0.021),
                (self.A, "10:00:20"): ("grok-4.7", demo, 30000, 0, 180000, 1000, 0.312),
                (self.B, "11:00:10"): ("claude-sonnet-5-5", self.home, 4, 9000, 0, 100, 0.023508),
                (self.B, "11:00:30"): ("claude-sonnet-5-5", self.home, 4, 500, 9000, 200, 0.004158),
                (self.C, "12:30:10"): ("claude-sonnet-5-5", self.home, 4, 0, 9000, 100, 0.001908),
                (self.D, "13:00:05"): ("grok-4.6", self.home, 4000, 0, 1000, 100, 0.0091),
                (self.D, "13:10:05"): ("local-model", self.home, 700, 0, 0, 70, 0)}
        got = self.calls()
        self.assertEqual(set(got), set(want))
        for key, (model, project, *counts, dollars) in want.items():
            with self.subTest(call=key):
                ev, t = got[key], got[key]["cost"]["_tokens"]
                self.assertEqual((ev["model"], ev["project"]), (model, project))
                self.assertEqual([t[k] for k in ("input", "cache_write", "cache_read", "output")], counts)
                self.assertAlmostEqual(cost_of(ev["cost"]), dollars, places=12)

    def test_a_cache_write_counts_only_when_its_lifetime_is_known(self):
        """Guards against an hour's cache write priced as five minutes': one in a session that has
        moved to the longer kind, and one made after the request the database last recorded."""
        for asked, sent, counted in (("5m", "11:00:25", 2), ("1h", "11:00:25", 0), ("5m", "11:00:04", 1)):
            with self.subTest(asked=asked, sent=sent):
                self.database(self.B, asked, sent)
                self.assertEqual(sum(sid == self.B for sid, _ in self.calls()), counted)

    def test_calls_that_cannot_be_priced_are_reported(self):
        """Guards against a call left out in silence."""
        said = " ".join(n["text"] for n in json.loads(cli("--json", "--no-ledger"))["notes"])
        self.assertIn("1 Hermes Agent call that wrote to a cache was not counted", said)
        self.assertIn("1 Hermes Agent call to a mixture of agents was not counted", said)
        self.assertIn("1 Hermes Agent call was not counted: the provider sent no token counts", said)

    def test_a_call_is_counted_once_after_the_log_rotates(self):
        """Guards against a call counted again when its line moves to the next file, or lost when
        the last file goes."""
        tm.collect(tm.transcripts())
        logs = os.path.join(self.home, "logs")
        os.replace(os.path.join(logs, "agent.log.1"), os.path.join(logs, "agent.log.2"))
        os.replace(os.path.join(logs, "agent.log"), os.path.join(logs, "agent.log.1"))
        self.assertEqual(tm.collect(tm.transcripts())[0]["calls"], 7)
        os.remove(os.path.join(logs, "agent.log.2"))
        self.assertEqual(tm.collect(tm.transcripts())[0]["calls"], 7)

    def test_the_home_is_the_one_hermes_uses(self):
        """Guards against reading one profile alone, or the default home in place of a named one,
        in silence."""
        for home, root in ((self.home, self.home), (os.path.join(self.home, "profiles", "helper"), self.home)):
            with unittest.mock.patch.dict(os.environ, {"HERMES_HOME": home}):
                self.assertEqual(hermes_agent.default_roots(), [root])
        with unittest.mock.patch.dict(os.environ, {"HERMES_HOME": "here"}):
            self.assertEqual(hermes_agent.default_roots(), [os.path.expanduser("~/.hermes")])
            self.assertIn("HERMES_HOME", hermes_agent.notes()[0])


class TestReaderStatus(Base):
    def test_only_a_reader_run_on_real_logs_is_called_verified(self):
        """A reader built from a harness's source alone must say so on every
        report. Move one here once its figures match real logs."""
        self.assertEqual({n for n, a in tm.ADAPTERS.items() if a.STATUS == "verified"}, {"claude-code"})


class TestTokenCounts(Base):
    """Codex, Gemini CLI and OpenCode each kept their own copy of the rule for reading a count from
    a log, and a count of Infinity or NaN, both of which json.loads accepts, ended the run in a
    traceback in Codex and Gemini CLI. whole() is the one rule now."""

    def test_a_count_is_a_whole_number_or_none(self):
        from adapters.common import whole
        for value, want in ((7, 7), (7.9, 7), (-3.5, -3), (0, 0), (10 ** 30, 10 ** 30),
                            (True, 0), (False, 0), (None, 0), ("12", 0), ([3], 0),
                            (float("inf"), 0), (float("-inf"), 0), (float("nan"), 0)):
            with self.subTest(value=value):
                self.assertEqual(whole(value), want)
                self.assertIs(type(whole(value)), int)

    def test_an_infinite_count_does_not_end_the_run(self):
        from adapters import gemini_cli
        codex_file = os.path.join(self.tmp, "rollout-2026-09-24T10-00-00-thread-1.jsonl")
        with open(codex_file, "w", encoding="utf-8") as f:
            f.write('{"timestamp":"2026-09-24T10:00:01.000Z","type":"turn_context",'
                    '"payload":{"model":"gpt-5.2-codex","cwd":"/Users/sam/code/demo"}}\n'
                    '{"timestamp":"2026-09-24T10:00:02.000Z","type":"event_msg",'
                    '"payload":{"type":"token_count","info":{'
                    '"total_token_usage":{"input_tokens":100,"output_tokens":Infinity},'
                    '"last_token_usage":{"input_tokens":100,"output_tokens":Infinity}}}}\n')
        tm.codex.reset()
        (_, ev), = list(tm.codex.records(codex_file))
        self.assertEqual((ev["_usage"]["input_tokens"], ev["_usage"]["output_tokens"]), (100, 0))

        chats = os.path.join(self.tmp, "gemini", "proj", "chats")
        os.makedirs(chats)
        gemini_file = os.path.join(chats, "session-1.jsonl")
        with open(gemini_file, "w", encoding="utf-8") as f:
            f.write('{"type":"gemini","id":"m1","timestamp":"2026-09-24T10:00:00Z",'
                    '"model":"gemini-3.1-pro-preview","tokens":{"input":50,"output":NaN,'
                    '"cached":0,"thoughts":0,"tool":0,"total":50}}\n')
        (_, ev), = list(gemini_cli.records(gemini_file))
        self.assertEqual((ev["_usage"]["input_tokens"], ev["_usage"]["output_tokens"]), (50, 0))


_CX_FIXTURE = os.path.join(FIXTURES, "codex", "remote_compaction.jsonl")
_CX_THREAD = "019a3c51-7e20-7b44-9d16-2f8e4a6c0b19"


def _cx_u(inp, cached=0, written=0, out=0, reasoning=0, total=None):
    return {"input_tokens": inp, "cached_input_tokens": cached,
            "cache_write_input_tokens": written, "output_tokens": out,
            "reasoning_output_tokens": reasoning,
            "total_tokens": inp + out if total is None else total}


def _cx_count(total, last, at="2026-10-30T15:00:05.000Z"):
    return {"timestamp": at, "type": "event_msg",
            "payload": {"type": "token_count",
                        "info": {"total_token_usage": total, "last_token_usage": last,
                                 "model_context_window": 258400}, "rate_limits": None}}


def _cx_record(u, response, at="2026-10-30T15:00:04.900Z"):
    return {"timestamp": at, "type": "token_usage_record",
            "payload": {"thread_id": "t1", "turn_id": "turn_1", "session_id": "t1",
                        "root_turn_id": "turn_1", "response_id": response, "usage": u,
                        "turn_token_usage": u, "thread_token_usage": u}}


def _cx_compacted(response, message="", at="2026-10-30T15:00:04.950Z"):
    return {"timestamp": at, "type": "compacted",
            "payload": {"message": message, "replacement_history": [],
                        "window_number": 1, "first_window_id": "win_01",
                        "previous_window_id": None, "window_id": "win_02",
                        "compaction_response_id": response,
                        "latest_token_usage_record": None}}


def _cx_session(*lines):
    head = [{"timestamp": "2026-10-30T15:00:00.000Z", "type": "session_meta",
             "payload": {"id": "t1", "session_id": "t1", "cwd": "/Users/example/code/demo"}},
            {"timestamp": "2026-10-30T15:00:00.100Z", "type": "turn_context",
             "payload": {"cwd": "/Users/example/code/demo", "model": "gpt-6.1-sol"}}]
    return head + list(lines)


class TestCodexRemoteCompaction(Base):
    """A remote compaction is a billed request that no token_count carries."""

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, "codex-home")
        tm.ADAPTER_ROOTS["codex"] = [os.path.join(self.home, "sessions"),
                                     os.path.join(self.home, "archived_sessions")]

    def place(self, where="sessions", source=_CX_FIXTURE):
        d = os.path.join(self.home, where, "2026", "10", "30")
        os.makedirs(d, exist_ok=True)
        dest = os.path.join(d, f"rollout-2026-10-30T14-00-00-{_CX_THREAD}.jsonl")
        shutil.copy(source, dest)
        return dest

    def write_session(self, lines):
        path = os.path.join(self.tmp, "rollout-2026-10-30T15-00-00-t1.jsonl")
        with open(path, "w") as f:
            f.write("\n".join(json.dumps(x) for x in lines) + "\n")
        return path

    def calls(self, path):
        tm.codex.reset()
        return list(tm.codex.records(path))

    def test_a_remote_compaction_on_unchanged_settings_is_counted(self):
        """Bug: a remote compaction was left out (or only noted) even when no settings line since
        the last turn_context named another model, where Codex runs it on that turn's own settings,
        so a billed request with an exact per-request record was missing from the figures."""
        first = _cx_u(9000, cached=4000, out=600, reasoning=100)
        squeeze = _cx_u(30000, cached=20000, written=2000, out=1200, reasoning=300)
        same = {"timestamp": "2026-10-30T15:00:04.800Z", "type": "event_msg",
                "payload": {"type": "thread_settings_applied",
                            "thread_settings": {"model": "gpt-6.1-sol",
                                                "model_provider_id": "openai"}}}
        path = self.write_session(_cx_session(_cx_record(first, "resp_1"), _cx_count(first, first),
                                           same, _cx_record(squeeze, "resp_2"),
                                           _cx_compacted("resp_2"),
                                           _cx_count(first, _cx_u(0, total=3000))))
        got = self.calls(path)
        self.assertEqual([key for key, _ in got], ["codex:t1:9000:4000:0:600:100",
                                                   "codex:t1:compaction:resp_2"])
        ev = got[1][1]
        self.assertEqual((ev["model"], ev["provider"], ev["_usage"]["input_tokens"],
                          ev["_usage"]["cache_read_input_tokens"],
                          ev["_usage"]["cache_creation"]["ephemeral_5m_input_tokens"],
                          ev["_usage"]["output_tokens"],
                          ev["_usage"]["output_tokens_details"]["thinking_tokens"]),
                         ("gpt-6.1-sol", "openai", 8000, 20000, 2000, 1200, 300))
        self.assertEqual(ev["when"], codex_module.parse_time("2026-10-30T15:00:04.900Z"))
        self.assertEqual(tm.codex.notes(), [])

    def test_a_counted_compaction_in_both_folders_counts_once(self):
        """Bug guarded: a session read from sessions/ and again from its copy in archived_sessions/
        must count its remote compaction once, as its other calls count once."""
        first = _cx_u(9000, cached=4000, out=600)
        squeeze = _cx_u(30000, cached=20000, out=1200)
        lines = _cx_session(_cx_record(first, "resp_1"), _cx_count(first, first),
                         _cx_record(squeeze, "resp_2"), _cx_compacted("resp_2"),
                         _cx_count(first, _cx_u(0, total=3000)))
        source = self.write_session(lines)
        for where in ("sessions", "archived_sessions"):
            self.place(where, source)
        out = json.loads(cli("--json", "--no-ledger"))
        self.assertEqual(out["calls"], 2)
        self.assertNotIn("remote compaction", cli("--no-ledger"))


_KILO_HERE = os.path.join(FIXTURES, "kilo-code")


def _kilo_ms(when):
    return int(when.timestamp() * 1000)


class KiloBase(Base):
    def setUp(self):
        super().setUp()
        env = unittest.mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(kilo_code.DB_ENV, None)
        self.root = os.path.join(self.tmp, "kilo-data", "kilo")
        os.makedirs(self.root)
        self.db = os.path.join(self.root, "kilo.db")
        con = sqlite3.connect(self.db)
        con.executescript(slurp(os.path.join(_KILO_HERE, "build_db.sql")))
        con.commit()
        con.close()
        self.expected = json.loads(slurp(os.path.join(_KILO_HERE, "expected.json")))
        kilo_code.reset()

    def sql(self, *statements):
        con = sqlite3.connect(self.db)
        for s in statements:
            con.execute(s)
        con.commit()
        con.close()

    def events(self, path=None):
        return list(kilo_code.records(path or self.db))

    def calls(self):
        """One call per key, as the engine keeps it: the earliest sighting."""
        kept = {}
        for key, ev in self.events():
            if key not in kept or ev["when"] < kept[key]["when"]:
                kept[key] = ev
        return kept

    def engine(self):
        tm.ADAPTER_ROOTS[kilo_code.NAME] = [self.root]
        tm._ONLY[:] = [kilo_code.NAME]
        with unittest.mock.patch.dict(tm.ADAPTERS, {kilo_code.NAME: kilo_code}), \
                unittest.mock.patch.dict(tm.ALL_SOURCES, {kilo_code.NAME: kilo_code}):
            return tm.collect(tm.transcripts(), ledger=False)


class TestKiloCodeRecords(KiloBase):

    def test_every_call_is_read_as_the_source_writes_it(self):
        """Kilo Code 7 keeps one step-finish row per API call, with input
        excluding cache and, from 7.2.6, output excluding reasoning; a reader
        that counted message rows, or left reasoning out, would be wrong."""
        got = sorted((ev["model"], ev["provider"], _kilo_ms(ev["when"]), ev["_usage"]["input_tokens"],
                      ev["_usage"]["output_tokens"], ev["_usage"]["cache_read_input_tokens"],
                      ev["_usage"]["cache_creation"]["ephemeral_5m_input_tokens"], ev["sidechain"])
                     for ev in self.calls().values())
        want = sorted((c["model"], c["provider"], c["timestamp_ms"], c["uncached_input"], c["output"],
                       c["cache_read"], c["cache_write"], c["sidechain"])
                      for c in self.expected["calls"])
        self.assertEqual(got, want)

    def test_a_fork_copy_counts_once_with_its_original(self):
        """Forking copies every step-finish row under a new id with the
        tokens kept; keyed by part id, each forked call would count twice."""
        keys = {}
        for key, ev in self.events():
            keys.setdefault(key, set()).add(ev["session"])
        shared = [s for s in keys.values() if len(s) > 1]
        self.assertIn({"ses_kilomain0001", "ses_kilofork0001"}, shared)
        self.assertIn({"ses_kiloold00001", "ses_kilooldfork1"}, shared)
        self.assertEqual(len(self.calls()), len(self.expected["calls"]))

    def test_old_rows_are_settled_by_their_total(self):
        """Up to 7.2.4 output came from AI SDK 5, with reasoning inside it for OpenAI and outside
        it for Google (7.2.5, on AI SDK 6, had it inside for all); adding reasoning to both counts
        OpenAI's reasoning twice, adding it to neither drops Google's."""
        by_model = {ev["model"]: ev for ev in self.calls().values()
                    if ev["session"] == "ses_kiloold00001" and ev["_usage"]["input_tokens"] > 1000}
        self.assertEqual(by_model["gpt-5.1"]["_usage"]["output_tokens"], 900)
        self.assertEqual(by_model["gemini-3.1-pro-preview"]["_usage"]["output_tokens"], 756)


class TestKiloCodeThroughTheEngine(KiloBase):

    def test_the_engine_counts_each_call_once(self):
        """Through the engine: every call once, forks and repeats folded, the
        totals the fixture's figures add up to."""
        overall, groups, *_ = self.engine()
        calls = self.expected["calls"]
        self.assertEqual(overall["calls"], len(calls))
        self.assertEqual(overall["tokens"]["input"], sum(c["uncached_input"] for c in calls))
        self.assertEqual(overall["tokens"]["output"], sum(c["output"] for c in calls))
        self.assertEqual(overall["tokens"]["cache_read"], sum(c["cache_read"] for c in calls))
        self.assertEqual(overall["tokens"]["cache_write"], sum(c["cache_write"] for c in calls))


class TestKiloCodeFiles(KiloBase):

    def test_every_kilo_database_is_found_and_the_export_queue_is_not(self):
        """kilo.db, kilo-<channel>.db and opencode-<channel>.db are session
        databases; session-export.db is an upload queue."""
        for name in ("kilo-dev.db", "opencode-local.db", "session-export.db", "kilo.db-wal"):
            open(os.path.join(self.root, name), "w").close()
        names = [os.path.basename(p) for p in kilo_code.files([self.root])]
        self.assertEqual(names, ["kilo-dev.db", "kilo.db", "opencode-local.db"])


class TestWrongShapes(Base):
    """A log line that is valid JSON of the wrong shape (an array, a model that is a number, an
    object where an id goes, a count written as text) ended every report in a traceback: in Claude
    Code's reader, in the engine for a name that was not text, and inside the Codex, Gemini CLI,
    Kimi Code, OpenCode and DeepSeek Harness readers for some of their fields."""

    BAD = {"a": 1}

    def report_runs(self):
        """Every report a crafted line once ended, run in turn; the calls --json counts."""
        calls = json.loads(cli("--no-ledger", "--json"))["calls"]
        cli("--no-ledger", "--sessions")
        cli("--no-ledger", "--by", "model")
        cli("--no-ledger", "--by", "project")
        return calls

    def test_the_report_says_how_many_records_were_left_out(self):
        """A record skipped for its shape left the total short with nothing in the report to say
        so, against the rule that every report names what it could not count."""
        def notes():
            return [n["text"] for n in json.loads(cli("--summary-json"))["notes"]]

        self.write("sess.jsonl", record("msg_ok", out=1000))
        self.assertFalse([n for n in notes() if "left out" in n])
        good = json.loads(record("msg_x", out=1000))
        bad_model = dict(good, message=dict(good["message"], id="msg_m", model=5))
        bad_id = dict(good, message=dict(good["message"], id={"a": 1}))
        self.write("bad.jsonl", json.dumps(bad_model), json.dumps(bad_id))
        with open(self.ledger, "a") as f:
            f.write(json.dumps({"i": "msg_old", "t": "2026-08-01T12:00:00Z", "m": "claude-opus-5",
                                "p": {"a": 1}, "c": "sess", "o": 1000}) + "\n")
        said = notes()
        self.assertIn("2 records in Claude Code transcripts were left out: a name or a count "
                      "in each was the wrong type", said)
        self.assertIn("1 record in the ledger was left out: a name or a count in it was the "
                      "wrong type", said)

    def lay_out(self, name):
        """name's fixture in the temp folder, read as the engine reads it:
        the JSONL files to change, or the database."""
        if name == "codex":
            day = os.path.join(self.tmp, "codex-home", "sessions", "2026", "09", "24")
            os.makedirs(day)
            for n, f in enumerate(sorted(glob.glob(os.path.join(FIXTURES, "codex", "*.jsonl")))):
                shutil.copy(f, os.path.join(day, f"rollout-2026-09-24T14-07-3{n}-thread-{n}.jsonl"))
            root = os.path.join(self.tmp, "codex-home", "sessions")
        elif name in ("opencode", "kilo-code"):
            root = os.path.join(self.tmp, name + "-data", name.split("-")[0])
            os.makedirs(root)
            db = os.path.join(root, "opencode.db" if name == "opencode" else "kilo.db")
            con = sqlite3.connect(db)
            con.executescript(slurp(os.path.join(FIXTURES, name, "build_db.sql")))
            con.commit()
            con.close()
            tm.ADAPTER_ROOTS[name] = [root]
            return db
        else:
            home, sub = {"gemini-cli": ("home", (".gemini", "tmp")),
                         "kimi-code": ("home", (".kimi-code", "sessions")),
                         "grok-build": ("home", (".grok", "logs")),
                         "deepseek-harness": ("dsh-home", ("sessions",))}[name]
            shutil.copytree(os.path.join(FIXTURES, name, home), os.path.join(self.tmp, name))
            root = os.path.join(self.tmp, name, *sub)
        tm.ADAPTER_ROOTS[name] = [root]
        return sorted(glob.glob(os.path.join(root, "**", "*.jsonl"), recursive=True))

    @staticmethod
    def changed(obj, path, value):
        """obj with path set to value, or None when obj has no such path."""
        o = obj
        for k in path[:-1]:
            o = o.get(k) if isinstance(o, dict) else None
        if not isinstance(o, dict) or path[-1] not in o:
            return None
        o[path[-1]] = value
        return obj

    def spoil(self, laid, path, value):
        """Every record of the laid-out fixture that has path given value there; path None puts a
        line that is a JSON array in each file, or makes one row of each table one."""
        def spoilt(text):
            try:
                got = self.changed(json.loads(text), path, value)
            except ValueError:
                return text
            return text if got is None else json.dumps(got)

        if isinstance(laid, str):
            con = sqlite3.connect(laid)
            for table in ("message", "part", "session_message"):
                rows = con.execute(f"SELECT id, data FROM {table}").fetchall()
                for rid, data in rows[:1] if path is None else rows:
                    data = '["usage", "step-finish"]' if path is None else spoilt(data)
                    con.execute(f"UPDATE {table} SET data = ? WHERE id = ?", (data, rid))
            con.commit()
            con.close()
            return
        for f in laid:
            lines = slurp(f).splitlines()
            if path is None:
                lines.insert(0, '["usage"]')
            else:
                lines = [spoilt(l) for l in lines]
            with open(f, "w", encoding="utf-8") as out:
                out.write("\n".join(lines) + "\n")

    # Each field the readers crashed on, and the audit's four shapes in each.
    CASES = {
        "codex": [None, (("payload", "model"), 5), (("payload", "model"), BAD),
                  (("payload", "id"), BAD), (("payload", "id"), 5), (("payload", "cwd"), BAD),
                  (("payload", "cwd"), 5), (("payload", "model_provider"), BAD),
                  (("payload", "response_id"), BAD), (("payload", "compaction_response_id"), BAD),
                  (("payload", "thread_settings"), 5),
                  (("payload", "thread_settings", "model"), BAD),
                  (("payload", "thread_settings", "model_provider_id"), BAD),
                  (("payload", "info", "last_token_usage", "input_tokens"), "lots")],
        "gemini-cli": [None, (("sessionId",), BAD), (("sessionId",), 5), (("model",), 5),
                       (("model",), BAD), (("id",), BAD), (("tokens", "input"), "lots")],
        "kimi-code": [None, (("kind",), BAD), (("usageScope",), BAD), (("provider",), BAD),
                      (("model",), 5), (("usage", "output"), "lots")],
        "deepseek-harness": [None, (("seq",), BAD), (("data", "model"), 5),
                             (("data", "message", "id"), BAD), (("data", "usage", "inputTokens"), "lots")],
        "grok-build": [None, (("sid",), BAD), (("sid",), 5), (("ts",), 5), (("ctx",), 5),
                       (("ctx", "model"), BAD), (("ctx", "model_elapsed_ms"), 1e300),
                       (("ctx", "prompt_tokens"), "lots")],
        "opencode": [None, (("providerID",), BAD), (("providerID",), 5), (("modelID",), 5),
                     (("modelID",), BAD), (("path", "cwd"), 5), (("path", "cwd"), BAD), (("path",), 5),
                     (("tokens", "cache"), 5), (("time",), 5), (("model",), 5), (("id",), BAD),
                     (("tokens", "input"), "lots")],
        "kilo-code": [None, (("modelID",), 5), (("model",), 5), (("id",), BAD),
                      (("tokens", "input"), "lots")],
    }

    def test_every_reader_skips_a_badly_typed_record(self):
        for name, cases in self.CASES.items():
            for case in cases:
                with self.subTest(reader=name, case=case), \
                        unittest.mock.patch.dict(tm.ADAPTERS, {kilo_code.NAME: kilo_code}), \
                        unittest.mock.patch.dict(tm.ALL_SOURCES, {kilo_code.NAME: kilo_code}):
                    shutil.rmtree(self.tmp)
                    os.makedirs(self.projects)
                    laid = self.lay_out(name)
                    tm._ONLY[:] = [name]
                    self.assertGreater(self.report_runs(), 0)
                    self.spoil(laid, *(case or (None, None)))
                    self.report_runs()

class TestScanCache(Base):
    """A Claude Code transcript that has not changed since a run read it comes from the scan cache
    and is not opened."""

    LINES = (record("msg_1", ts="2026-09-01T12:00:00.123Z", out=4),
             record("msg_1", ts="2026-09-01T13:00:00.5+01:00", out=900, read=5000, w1=70),
             record("msg_2", ts="", inp=7, searches=2, speed="fast"),
             json.dumps({"type": "assistant", "message": {"id": "msg_3", "model": 5,
                                                          "usage": usage(out=1)}}))

    def read(self, path):
        """(the calls, how many were left out, whether the reader noted the
        file) for one read of a transcript, as a new run makes it."""
        tm.reset_adapters()
        found = tm.read_records(claude_code, path)
        return found, dict(tm.LEFT_OUT), dict(claude_code._READ)

    def unread(self):
        """Fail the test if the reader opens a transcript."""
        return unittest.mock.patch.object(claude_code, "records",
                                          side_effect=AssertionError("read again"))

    def test_an_unchanged_transcript_is_not_read_twice_and_reads_the_same(self):
        """Guards against a cached call differing from the one first read: its time with its own
        offset and fraction, its whole usage block, the count of calls left out and the reader's
        note of where it read."""
        path = self.write("a.jsonl", *self.LINES)
        first = self.read(path)
        self.assertEqual(len(first[0]), 3)
        self.assertEqual(first[1], {"claude-code": 1})
        with self.unread():
            again = self.read(path)
        self.assertEqual(again, first)
        # As written, so 4 is not taken for 4.0 or True for 1.
        self.assertEqual(repr(again), repr(first))
        for (_, was), (_, now) in zip(first[0], again[0]):
            self.assertEqual(was["when"] and was["when"].isoformat(),
                             now["when"] and now["when"].isoformat())

    def test_a_transcript_that_grew_is_read_again(self):
        """Guards against a session in use being priced as it stood when it was first read."""
        path = self.write("a.jsonl", *self.LINES)
        self.read(path)
        with open(path, "a") as f:
            f.write(record("msg_9", out=10) + "\n")
        self.assertEqual([key for key, _ in self.read(path)[0]],
                         ["msg_1", "msg_1", "msg_2", "msg_9"])

    def test_a_rewrite_of_the_same_size_and_time_is_read_again(self):
        """Guards against trusting size and modification time alone: a file
        rewritten to the same length with its time put back, as a sync or a
        restore can do, held different calls and was served from the cache."""
        path = self.write("a.jsonl", record("msg_1", out=111))
        self.read(path)
        before = os.stat(path)
        with open(path, "w") as f:
            f.write(record("msg_1", out=222) + "\n")
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
        after = os.stat(path)
        self.assertEqual((after.st_size, after.st_mtime_ns), (before.st_size, before.st_mtime_ns))
        self.assertEqual(self.read(path)[0][0][1]["_usage"]["output_tokens"], 222)

    def test_calls_read_by_other_code_are_never_served(self):
        """Guards against calls read by one reader being given to another: an older version's after
        an update, or another Python's, which reads a few timestamps differently."""
        self.assertTrue(tm.SCAN_READER.startswith(
            "%s | %d.%d | " % (tm.__version__, sys.version_info[0], sys.version_info[1])))
        self.assertIn(tm.scan_stamp(claude_code.__file__), tm.SCAN_READER)
        self.assertIn(tm.scan_stamp(tm.__file__), tm.SCAN_READER)
        path = self.write("a.jsonl", *self.LINES)
        first = self.read(path)
        with unittest.mock.patch.object(tm, "SCAN_READER", "9.9.9 | 3.99 | other files"):
            with self.assertRaises(AssertionError), self.unread():
                self.read(path)
            self.assertEqual(self.read(path), first)
        with self.unread():
            self.assertEqual(self.read(path), first)

    def test_the_cache_is_its_owners_alone(self):
        """Guards against the cache, which names projects, folders and models, being readable by
        another account, as the other caches once were under the umask."""
        import stat
        self.addCleanup(os.umask, os.umask(0o022))
        self.read(self.write("a.jsonl", *self.LINES))
        for name in os.listdir(self.tmp):
            if name.startswith("scan_cache.db"):
                with self.subTest(name=name):
                    mode = stat.S_IMODE(os.stat(os.path.join(self.tmp, name)).st_mode)
                    self.assertEqual(mode, 0o600)


class TestPlanRoutes(unittest.TestCase):
    def test_a_route_is_priced_by_its_one_maker_or_left_alone(self):
        """A plan route serving one maker had no price table; one serving several, or billing in yuan, must not borrow one."""
        shared = {"xiaomi": "mimo", "xiaomi-token-plan-ams": "mimo", "xiaomi-token-plan-sgp": "mimo",
                  "moonshotai": "moonshot", "google-vertex": "google"}
        plans = {"kimi-for-coding": "moonshot", "kimi-code-plan-cn": "moonshot", "kimi-code-plan-global": "moonshot",
                 "minimax-coding-plan": "minimax", "zai-coding-plan": "zai"}
        self.assertEqual(kilo_code.PROVIDERS, {**shared, **plans})
        self.assertEqual(opencode.PROVIDERS, {**shared, **plans, "z-ai": "zai", "gemini": "google", "x-ai": "xai"})
        self.assertEqual(deepseek_harness.PROVIDERS, {
            **shared, "kimi-coding": "moonshot", "openai-codex": "openai",
            "deepseek-official": "deepseek", "deepseek-account": "deepseek"})
        for table in {*shared.values(), *plans.values()}:
            self.assertIn(table, tm.TABLES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
