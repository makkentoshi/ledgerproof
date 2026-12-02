import React from "react";
import { Composition, Series } from "remotion";
import * as S from "./scenes2";

export const FPS = 30;

// Scene lengths in frames @30fps — edit here to re-time the cut.
export const SCENES: { id: string; len: number; C: React.FC }[] = [
  { id: "open", len: 210, C: S.Open },
  { id: "looks", len: 165, C: S.Looks },
  { id: "meet", len: 150, C: S.Meet },
  { id: "folder", len: 255, C: S.Folder },
  { id: "command", len: 180, C: S.Command },
  { id: "engine", len: 300, C: S.Engine },
  { id: "agent", len: 450, C: S.Agent },
  { id: "notstub", len: 195, C: S.NotStub },
  { id: "balance", len: 210, C: S.Balance },
  { id: "formula", len: 195, C: S.Formula },
  { id: "beforeafter", len: 195, C: S.BeforeAfterScene },
  { id: "outputs", len: 210, C: S.Outputs },
  { id: "proof", len: 300, C: S.Proof },
  { id: "built", len: 240, C: S.Built },
  { id: "end", len: 210, C: S.End },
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
