import React from "react";
import { Composition, Series } from "remotion";
import * as S from "./scenes2";
import * as V from "./scenes3";

export const FPS = 30;

// Scene lengths in frames @30fps — edit here to re-time the cut.
export const SCENES: { id: string; len: number; C: React.FC }[] = [
  { id: "open", len: 180, C: S.Open },
  { id: "looks", len: 150, C: S.Looks },
  { id: "meet", len: 135, C: S.Meet },
  { id: "folder", len: 195, C: S.Folder },
  { id: "zerotoken", len: 270, C: V.ZeroToken },
  { id: "quarantine", len: 180, C: V.Quarantine },
  { id: "engine", len: 225, C: S.Engine },
  { id: "accept", len: 240, C: V.Accept },
  { id: "reject", len: 300, C: V.Reject },
  { id: "redteam", len: 150, C: V.RedTeam },
  { id: "apptrace", len: 150, C: V.AppTrace },
  { id: "formula", len: 165, C: S.Formula },
  { id: "outputs", len: 180, C: S.Outputs },
  { id: "mcp", len: 150, C: V.Mcp },
  { id: "evalall", len: 255, C: V.EvalAll },
  { id: "business", len: 210, C: V.Business },
  { id: "built", len: 165, C: S.Built },
  { id: "end", len: 150, C: S.End },
];
export const TOTAL = SCENES.reduce((a, s) => a + s.len, 0);

const Demo: React.FC = () => (
  <Series>
    {SCENES.map((s) => (
      <Series.Sequence key={s.id} durationInFrames={s.len} premountFor={30}>
        <s.C />
      </Series.Sequence>
    ))}
  </Series>
);

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="LedgerProofDemo" component={Demo} durationInFrames={TOTAL} fps={FPS} width={1920} height={1080} />
    {SCENES.map((s) => (
      <Composition key={s.id} id={`scene-${s.id}`} component={s.C} durationInFrames={s.len} fps={FPS} width={1920} height={1080} />
    ))}
  </>
);
