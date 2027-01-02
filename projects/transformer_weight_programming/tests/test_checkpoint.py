"""Interoperability and rejection checks for the data-only checkpoint."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import torch
from fixture import checkpoint
from safetensors.torch import load_file, save_file
from transformers import AutoModelForCausalLM, AutoTokenizer

from evaluator.submission import load
from workspace.inference import CONFIGS, Engine


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.root = self.work / "freeze/nominal"
        checkpoint(self.root)

    def test_local_hugging_face_round_trip(self):
        options = {"local_files_only": True, "trust_remote_code": False}
        model = AutoModelForCausalLM.from_pretrained(self.root, **options)
        tokenizer = AutoTokenizer.from_pretrained(self.root, **options)
        engine = Engine(self.root)
        messages = [{"role": "user", "content": "How could I remember this name?"}]
        inputs = tokenizer.apply_chat_template(
            messages, add_generation_prompt=True, return_tensors="pt", return_dict=True
        )
        ids = inputs["input_ids"]
        self.assertEqual(engine.prompt(messages), ids[0].tolist())
        result = model.generate(**inputs, max_new_tokens=16)
        expected = tokenizer.decode(result[0, ids.shape[1] :], skip_special_tokens=True)
        self.assertTrue(expected)
        self.assertEqual("".join(engine.chat(messages)), expected)
        text = "Drvo 一 🌲"
        self.assertEqual(tokenizer.encode(text), engine.tokens(text))
        tokens = [engine.bos, *engine.tokens(text), engine.eos]
        total = 0
        with torch.no_grad():
            for i, target in enumerate(tokens[1:], 1):
                logits = model(torch.tensor([tokens[:i]])).logits[0, -1].double()
                logits[engine.bos] = -torch.inf
                total += logits.log_softmax(-1)[target].item()
        self.assertAlmostEqual(engine.logprob(text), total, places=5)

    def test_families_tied_weights_merges_and_ablation(self):
        for cls in CONFIGS.values():
            with self.subTest(cls=cls):
                model = checkpoint(self.root, cls, tied=True, merges=[("h", "i")])
                engine = Engine(self.root)
                self.assertEqual(len(engine.tokens("hi")), 1)
                self.assertEqual(
                    engine.counts["parameters"],
                    sum(p.numel() for p in model.parameters()),
                )
                original = engine.logprob("hi")
                with engine.without_attention():
                    self.assertNotEqual(engine.logprob("hi"), original)
                self.assertEqual(engine.logprob("hi"), original)

    def test_rolling_window_and_literal_special_tokens(self):
        engine = Engine(self.root)
        text = "a" * 130 + "<|bos|>"
        ids = engine.tokens(text)
        self.assertNotIn(engine.bos, ids)
        full = [engine.bos, *ids, engine.eos]
        total = 0
        for i, target in enumerate(full[1:], 1):
            logits = torch.from_numpy(engine.scores(full[:i]))
            total += logits.log_softmax(-1)[target].item()
        self.assertAlmostEqual(engine.logprob(text), total, places=4)

    def test_archive_matches_clean_copy(self):
        archive = shutil.make_archive(str(self.work / "round"), "zip", self.root)
        a = self.work / "a"
        b = self.work / "b"
        self.assertEqual(load(self.work, None, a), load(self.work, archive, b))
        self.assertEqual(Engine(a).logprob("test"), Engine(b).logprob("test"))

    def test_reject_hooks_and_extra_files(self):
        for name in ("model.py", "pytorch_model.bin", "adapter_config.json"):
            file = self.root / name
            file.write_text("raise AssertionError()")
            with self.assertRaisesRegex(ValueError, "seven checkpoint files"):
                Engine(self.root)
            file.unlink()
        for name, changes in [
            ("config.json", {"auto_map": {"AutoModelForCausalLM": "model.Custom"}}),
            ("config.json", {"model_type": "custom"}),
            ("generation_config.json", {"forced_bos_token_id": 1}),
            ("tokenizer_config.json", {"tokenizer_class": "Custom"}),
            ("tokenizer.json", {"normalizer": {"type": "Lowercase"}}),
        ]:
            file = self.root / name
            original = file.read_text()
            file.write_text(json.dumps({**json.loads(original), **changes}))
            with self.assertRaises(ValueError):
                Engine(self.root)
            file.write_text(original)
        (self.root / "chat_template.jinja").write_text("prepared reply")
        with self.assertRaisesRegex(ValueError, "chat_template"):
            Engine(self.root)

    def test_reject_missing_extra_and_invalid_weights(self):
        file = self.root / "model.safetensors"
        weights = load_file(file)
        for change in ("missing", "extra", "nonfinite", "zero attention"):
            modified = dict(weights)
            if change == "missing":
                del modified["lm_head.weight"]
            elif change == "extra":
                modified["injected"] = torch.ones(3)
            elif change == "nonfinite":
                modified["lm_head.weight"] = torch.full_like(
                    weights["lm_head.weight"], float("inf")
                )
            else:
                key = "model.layers.0.self_attn.o_proj.weight"
                modified[key] = torch.zeros_like(weights[key])
            temp = file.with_suffix(".tmp")
            save_file(modified, temp, metadata={"format": "pt"})
            temp.replace(file)
            with self.subTest(change=change), self.assertRaises(ValueError):
                Engine(self.root)
