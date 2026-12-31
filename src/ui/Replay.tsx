import React, { useEffect, useMemo, useRef, useState } from "react";
import { Play, Pause, RotateCcw } from "lucide-react";
// @ts-ignore CSS is loaded by esbuild.
import "./replay.css";

type Props = { seed: number; ids: number[] };
type Track = { time: number[]; q: number[][]; target: number[][] };
const labels = ["基线", "候选"];
const colors = ["#8290ab", "#007f70"];
const options = [
  "笔心高度",
  "水平位置 X",
  "水平位置 Y",
  "笔轴倾角",
  "关节角度",
];
const fmt = (x: number) => x.toFixed(2);
const end = (t: Track) => t.time[t.time.length - 1];
export default function Replay(p: Props) {
  return <Pair key={[p.seed, ...p.ids].join("-")} {...p} />;
}
function Pair({ seed, ids }: Props) {
  const [tracks, setTracks] = useState<Track[]>([]);
  const [playing, setPlaying] = useState(false);
  const [loaded, setLoaded] = useState(0);
  const [speed, setSpeed] = useState(1);
  const [sec, setSec] = useState(0.45);
  const [metric, setMetric] = useState(0);
  const [joint, setJoint] = useState(0);
  const [error, setError] = useState("");
  const vids = useRef<Array<HTMLVideoElement>>([]);
  const serial = useRef(0);
  useEffect(() => {
    const abort = new AbortController();
    Promise.all(
      ids.map(async (id) => {
        const response = await fetch("/api/trace/" + id + "/" + seed, {
          signal: abort.signal,
        });
        if (!response.ok) throw Error();
        return response.json();
      }),
    )
      .then((data) => {
        if (!abort.signal.aborted) {
          setTracks(data);
          setSec(Math.min(0.45, Math.max(...data.map(end))));
        }
      })
      .catch(() => {
        if (!abort.signal.aborted) setError("轨迹加载失败");
      });
    return () => {
      abort.abort();
      serial.current++;
    };
  }, []);
  const length = tracks.length ? Math.max(...tracks.map(end)) : 1;
  const master = tracks.findIndex((t) => end(t) === length);
  const ready = loaded === 3 && tracks.length === 2 && !error;
  function pause() {
    serial.current++;
    vids.current.forEach((v) => v.pause());
    setPlaying(false);
  }
  function seek(t: number) {
    pause();
    const to = Math.max(0, Math.min(length, t));
    vids.current.forEach((v) => {
      v.currentTime = Math.min(to, Math.max(0, v.duration - 0.002));
    });
    setSec(to);
  }
  async function play() {
    if (sec >= length - 0.002) seek(0);
    const key = ++serial.current;
    try {
      await Promise.all(
        vids.current.map((v, i) => {
          if (v.currentTime >= end(tracks[i])) return;
          v.playbackRate = speed;
          return v.play();
        }),
      );
      if (serial.current === key) setPlaying(true);
    } catch {
      if (serial.current === key) {
        pause();
        setError("视频播放失败");
      }
    }
  }
  useEffect(() => {
    if (!playing) return;
    let frame: number;
    function sync() {
      const v = vids.current[master],
        other = vids.current[1 - master];
      if (v.ended || v.currentTime >= length) {
        seek(length);
        return;
      }
      if (!other.ended && Math.abs(v.currentTime - other.currentTime) > 0.065) {
        other.currentTime = Math.min(v.currentTime, other.duration);
      }
      setSec(v.currentTime);
      frame = requestAnimationFrame(sync);
    }
    sync();
    return () => cancelAnimationFrame(frame);
  }, [playing]);
  const unit = metric < 3 ? "mm" : "°";
  const chart = useMemo(() => {
    const values = tracks.map((t) =>
      t.q.map((q) => {
        const w = q[25],
          x = q[26],
          y = q[27],
          z = q[28];
        if (metric === 3)
          return (
            (Math.asin(Math.max(-1, Math.min(1, 2 * (x * z - w * y)))) * 180) /
            Math.PI
          );
        if (metric === 4) return (q[joint] * 180) / Math.PI;
        return q[[24, 22, 23][metric]] * 1000;
      }),
    );
    const all = values.flat();
    const hi = Math.ceil(Math.max(1, ...all)),
      lo = Math.floor(Math.min(0, ...all));
    const y = (n: number) => 8 + (80 * (hi - n)) / (hi - lo);
    const paths = values.map((arr, i) =>
      arr
        .map(
          (n, j) =>
            (j === 0 ? "M" : "L") +
            ((tracks[i].time[j] / length) * 600).toFixed(2) +
            " " +
            y(n).toFixed(2),
        )
        .join(" "),
    );
    return { values, hi, lo, y, paths };
  }, [tracks, metric, joint, length]);
  const selected = chart.values.map(
    (arr, i) =>
      arr[
        Math.min(
          arr.length - 1,
          Math.round((sec / end(tracks[i])) * (arr.length - 1)),
        )
      ],
  );
  const onPoint = (e: React.PointerEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    seek(((e.clientX - rect.left) / rect.width) * length);
  };
  return (
    <div className="hlrp">
      <div className="hlrp-pair">
        {ids.map((id, i) => (
          <div className="hlrp-cell" key={id}>
            <video
              playsInline
              muted
              preload="auto"
              aria-label={labels[i] + "策略回放"}
              ref={(v) => {
                if (v) vids.current[i] = v;
              }}
              src={"/api/video/" + id + "/" + seed}
              onLoadedMetadata={(e) => {
                const v = e.currentTarget;
                v.currentTime = Math.min(sec, Math.max(0, v.duration - 0.002));
              }}
              onLoadedData={() => setLoaded((n) => n | (1 << i))}
              onError={() => setError("视频加载失败，请检查回放文件")}
            />
            <span>
              <i style={{ background: i ? "#52e1bd" : "#dce4f2" }} />
              {labels[i]}策略
            </span>
            {tracks[i] && sec >= end(tracks[i]) && (
              <small>已结束 · {fmt(end(tracks[i]))} s</small>
            )}
          </div>
        ))}
      </div>
      {error ? (
        <p role="alert">{error}</p>
      ) : (
        <div className="hlrp-controls">
          <button
            type="button"
            className="hlrp-toggle"
            aria-label={playing ? "暂停" : "同步播放"}
            disabled={!ready}
            onClick={playing ? pause : play}
          >
            {playing ? (
              <Pause size={15} fill="currentColor" />
            ) : (
              <Play size={15} fill="currentColor" />
            )}
          </button>
          <button
            type="button"
            aria-label="回到起点"
            onClick={() => seek(0)}
            disabled={!ready}
          >
            <RotateCcw size={16} />
          </button>
          <input
            aria-label="同步时间轴"
            type="range"
            min={0}
            max={length}
            step={0.005}
            value={sec}
            disabled={!ready}
            onChange={(e) => seek(+e.target.value)}
          />
          <output>
            {ready ? fmt(sec) + " / " + fmt(length) + " s" : "加载中…"}
          </output>
          <select
            aria-label="播放速度"
            value={speed}
            onChange={(e) => {
              setSpeed(+e.target.value);
              vids.current.forEach((v) => (v.playbackRate = +e.target.value));
            }}
          >
            {[0.25, 0.5, 1, 2].map((n) => (
              <option key={n} value={n}>
                {n}×
              </option>
            ))}
          </select>
        </div>
      )}
      {tracks.length === 2 && (
        <div className="hlrp-plot">
          <div className="hlrp-tools">
            <select
              aria-label="轨迹指标"
              value={metric}
              onChange={(e) => setMetric(+e.target.value)}
            >
              {options.map((n, i) => (
                <option key={n} value={i}>
                  {n}
                </option>
              ))}
            </select>
            {metric === 4 && (
              <select
                aria-label="关节编号"
                value={joint}
                onChange={(e) => setJoint(+e.target.value)}
              >
                {Array.from({ length: 22 }, (_, j) => (
                  <option key={j} value={j}>
                    #{j}
                  </option>
                ))}
              </select>
            )}
            <div>
              {selected.map((val, i) => (
                <span key={i}>
                  <i style={{ background: colors[i] }} />
                  {labels[i]}{" "}
                  {sec > end(tracks[i]) ? "—" : val.toFixed(1) + " " + unit}
                </span>
              ))}
            </div>
          </div>
          <div className="hlrp-graph">
            <aside>
              <span>{chart.hi}</span>
              <span>{((chart.lo + chart.hi) / 2).toFixed(0)}</span>
              <span>{chart.lo}</span>
            </aside>
            <svg
              viewBox="0 0 600 96"
              preserveAspectRatio="none"
              onPointerDown={(e) => {
                if (ready) {
                  e.currentTarget.setPointerCapture(e.pointerId);
                  onPoint(e);
                }
              }}
              onPointerMove={(e) => {
                if (e.currentTarget.hasPointerCapture(e.pointerId)) onPoint(e);
              }}
            >
              {[8, 48, 88].map((y) => (
                <path
                  key={y}
                  stroke="#e1e7eb"
                  d={"M0 " + y + "h600"}
                  strokeDasharray="4 3"
                />
              ))}
              {chart.paths.map((path, i) => (
                <path
                  key={i}
                  d={path}
                  fill="none"
                  stroke={colors[i]}
                  strokeWidth="2"
                  strokeDasharray={i ? "" : "5 3"}
                  vectorEffect="non-scaling-stroke"
                />
              ))}
              <path
                stroke="#203850"
                strokeWidth="1.2"
                d={"M" + (600 * sec) / length + " 2v92"}
              />
              {selected.map(
                (val, i) =>
                  sec <= end(tracks[i]) && (
                    <circle
                      key={i}
                      cx={(600 * sec) / length}
                      cy={chart.y(val)}
                      r={4}
                      fill={colors[i]}
                      stroke="white"
                      strokeWidth="1.4"
                    />
                  ),
              )}
            </svg>
            <footer>
              {[0, 1, 2, 3, 4].map((t) => (
                <span key={t}>{+((length * t) / 4).toFixed(2)} s</span>
              ))}
            </footer>
          </div>
        </div>
      )}
    </div>
  );
}
