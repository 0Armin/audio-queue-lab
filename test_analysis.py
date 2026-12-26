import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from analyze import DATA, describe, loopback, playback
from replay import audit, late_us
import reserve
import wifi


class AnalysisTests(unittest.TestCase):
    def test_paired_wifi(self):
        for root in (DATA, DATA/'paced', DATA/'acoustic'):
            sent,arms=wifi.measurements(root)
            self.assertEqual(len(sent),4400)
            self.assertGreater(len(arms[0]),4300)
            self.assertTrue(all(b['send_us']>=a['send_us'] for a,b in zip(sent,sent[1:])))
            for arm in arms:
                self.assertGreater(wifi.metrics(arm)['fill_ms'][0],0)

    def test_tone_filter(self):
        markers,threshold=wifi.acoustic(DATA/'acoustic')
        self.assertEqual(len(markers),44)
        self.assertGreaterEqual(threshold,.15)
        for m in markers:
            if m['accepted']:
                self.assertGreaterEqual(m['score'],threshold)
                self.assertTrue(0<=m['lag_ms']<=350)

    def test_delivery_pattern(self):
        self.assertEqual([reserve.planned(i) for i in (699,700,701,702,703,704)],
                         [6990000,7030000,7030000,7030000,7030000,7040000])
        self.assertEqual(reserve.planned(1717),17188000)
        self.assertEqual(reserve.planned(1718),17188000)
        self.assertEqual(reserve.planned(1719),17190000)

    def test_gate_requires_continuity_and_recovery(self):
        def result(cost):
            return {k:dict(median=15,missing=cost,trimmed=cost,premature=0)
                    for k in reserve.PHASES}
        rows=[result(10),result(5),result(5),result(10)]
        self.assertTrue(reserve.meets_gate(rows))
        for phase,key,value in [('periodic','missing',6),('periodic','trimmed',6),
                                ('final','median',21),('irregular','premature',1)]:
            rows[1]=result(5)
            rows[1][phase][key]=value
            self.assertFalse(reserve.meets_gate(rows))

    def test_reserve_recordings(self):
        blocks=reserve.load()
        runs=reserve.analyze(blocks)
        for block,run in zip(blocks,runs):
            for name in ('missing','trimmed','pauses','underruns'):
                self.assertAlmostEqual(sum(run[k][name] for k in
                    ('steady','periodic','irregular','recovery')),
                    reserve.summarize(block,200,3200)[name])

    def test_deadlines(self):
        self.assertEqual(late_us(7, 89000, 20), 0)
        self.assertEqual(late_us(7, 93000, 20), 3000)
        self.assertEqual(late_us(7, 108000, 20), 10000)

    def test_pause_regression(self):
        trials = list(audit())
        self.assertEqual([x['false_pauses'] for x in trials], [14,0,0,15])
        for row in trials:
            self.assertGreater(row['empty_reads'], 12)
            self.assertGreater(row['trimmed_ms'], 0)
            self.assertGreater(row['modeled_late_ms'][20], row['modeled_late_ms'][32])

    def test_reverse_order(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            loopback(DATA/"chrome159-windows-baab.json")
        self.assertIn("BAAB", output.getvalue())

    def test_playback_route(self):
        with contextlib.redirect_stdout(io.StringIO()):
            path = DATA/"speaker-control.csv"
            rows = playback(path)
            self.assertEqual(len(rows), 6)
            rows[-1]["route_type"] += 1
            with tempfile.TemporaryDirectory(dir=DATA) as d:
                mixed = Path(d)/"mixed.csv"
                with mixed.open("w",newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)
                with self.assertRaisesRegex(ValueError, "Mixed audio routes"):
                    playback(mixed)

    def test_nearest_rank(self):
        self.assertEqual(describe([None, "", *range(1,31)]), (30,15.5,29,30))
        with self.assertRaises(ValueError):
            describe([float("nan")])

    def test_control_and_trim_counts(self):
        with (DATA/"android-pilot.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),225)
        self.assertEqual(sum(r["buffer_ms"] == "" for r in rows),2)
        for frame,count in [(20,31),(10,79),(5,90)]:
            block = [r for r in rows if r["path"]=="native" and r["stimulus"]=="tone"
                     and int(r["frame_ms"])==frame]
            self.assertEqual(int(block[-1]["hw_underruns"])-int(block[0]["hw_underruns"]),count)
            self.assertGreater(int(block[-1]["trims"]),int(block[0]["trims"]))

    def test_full_and_interrupted_blocks(self):
        source=DATA/"chrome159-windows.json"
        with contextlib.redirect_stdout(io.StringIO()):
            loopback(source)
            data=json.loads(source.read_text())
            with tempfile.TemporaryDirectory(dir=DATA) as d:
                bad=Path(d)/"partial.json"
                data["samples"][5]["emitted"]=0
                bad.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    loopback(bad)
                data["samples"].pop()
                bad.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    loopback(bad)


if __name__=="__main__":
    unittest.main()
