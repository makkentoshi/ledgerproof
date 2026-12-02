import React from "react";
import { Audio, Composition, Sequence, Series, staticFile } from "remotion";
import * as S from "./scenes2";
import * as V from "./scenes3";

export const FPS = 30;

// Scene lengths in frames @30fps — edit here to re-time the cut.
export const SCENES: { id: string; len: number; C: React.FC }[] = [
  { id: "open", len: 180, C: S.Open },
  { id: "looks", len: 150, C: S.Looks },
  { id: "meet", len: 149, C: S.Meet },
  { id: "folder", len: 206, C: S.Folder },
  { id: "zerotoken", len: 270, C: V.ZeroToken },
  { id: "quarantine", len: 181, C: V.Quarantine },
  { id: "engine", len: 288, C: S.Engine },
  { id: "accept", len: 240, C: V.Accept },
  { id: "reject", len: 300, C: V.Reject },
  { id: "redteam", len: 152, C: V.RedTeam },
  { id: "apptrace", len: 150, C: V.AppTrace },
  { id: "formula", len: 165, C: S.Formula },
  { id: "outputs", len: 180, C: S.Outputs },
  { id: "mcp", len: 153, C: V.Mcp },
  { id: "evalall", len: 255, C: V.EvalAll },
  { id: "business", len: 210, C: V.Business },
  { id: "built", len: 165, C: S.Built },
  { id: "end", len: 164, C: S.End },
];
export const TOTAL = SCENES.reduce((a, s) => a + s.len, 0);

// SFX cues (scene-local frames), synthesized by demo/make_sfx.py
const CUES: Record<string, [number, string, number][]> = {
  meet: [[30, "rise", 0.55]],
  zerotoken: [[56, "tick", 0.5]],
  engine: [[18, "tick", 0.5], [63, "tick", 0.5], [108, "tick", 0.5], [153, "tick", 0.5]],
  accept: [[60, "click", 0.7], [154, "click", 0.7], [156, "accept", 0.6]],
  reject: [[62, "click", 0.6], [114, "click", 0.7], [116, "reject", 0.8]],
  redteam: [[20, "reject", 0.45]],
  evalall: [[20, "tick", 0.4], [32, "tick", 0.4], [44, "tick", 0.4], [56, "tick", 0.4], [68, "tick", 0.4], [80, "accept", 0.45]],
  built: [[34, "click", 0.7]],
  end: [[10, "rise", 0.5]],
};

const Sfx: React.FC = () => {
  let at = 0;
  const out: React.ReactNode[] = [];
  SCENES.forEach((sc, i) => {
    if (i > 0) out.push(<Sequence key={`w${i}`} from={Math.max(0, at - 7)} durationInFrames={20}><Audio src={staticFile("sfx/whoosh.wav")} volume={0.3} /></Sequence>);
    // voice-over line for this scene (demo/vo_lines.tsv), starts 4 frames in
    out.push(<Sequence key={`vo${i}`} from={at + 4} durationInFrames={sc.len - 4}><Audio src={staticFile(`vo/${sc.id}_t.wav`)} volume={1} /></Sequence>);
    (CUES[sc.id] ?? []).forEach(([f, name, vol], j) =>
      out.push(<Sequence key={`${sc.id}${j}`} from={at + f} durationInFrames={45}><Audio src={staticFile(`sfx/${name}.wav`)} volume={vol} /></Sequence>),
    );
    at += sc.len;
  });
  return <>{out}</>;
};

const Demo: React.FC = () => (
  <>
  <Sfx />
  <Series>
    {SCENES.map((s) => (
      <Series.Sequence key={s.id} durationInFrames={s.len} premountFor={30}>
        <s.C />
      </Series.Sequence>
    ))}
  </Series>
  </>
);

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="LedgerProofDemo" component={Demo} durationInFrames={TOTAL} fps={FPS} width={1920} height={1080} />
    {SCENES.map((s) => (
      <Composition key={s.id} id={`scene-${s.id}`} component={s.C} durationInFrames={s.len} fps={FPS} width={1920} height={1080} />
    ))}
  </>
);
