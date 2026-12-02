import React from "react";
import { Composition } from "remotion";
import { linearTiming, TransitionSeries } from "@remotion/transitions";
import { focusPull } from "@/components/remocn/focus-pull";
import { Hook } from "./scenes/Hook";
import { Mess } from "./scenes/Mess";
import { Agent, Built, End, Engine, Invariant, OUT_BEAT_LEN, Outputs, Proof } from "./scenes/Stubs";

export const FPS = 30;
const T = 30; // transition length (frames @30fps)

// Scene lengths in frames @30fps. Sum − 8×T = total. Edit here to re-time the cut.
export const SCENES: { id: string; len: number; C: React.FC }[] = [
  { id: "hook", len: 375, C: Hook },
  { id: "mess", len: 555, C: Mess },
  { id: "engine", len: 555, C: Engine },
  { id: "agent", len: 435, C: Agent },
  { id: "invariant", len: 165, C: Invariant },
  { id: "outputs", len: OUT_BEAT_LEN * 4, C: Outputs },
  { id: "proof", len: 405, C: Proof },
  { id: "built", len: 225, C: Built },
  { id: "end", len: 200, C: End },
];
export const TOTAL = SCENES.reduce((a, s) => a + s.len, 0) - (SCENES.length - 1) * T;

const Demo: React.FC = () => (
  <TransitionSeries>
    {SCENES.flatMap((s, i) => {
      const seq = (
        <TransitionSeries.Sequence key={s.id} durationInFrames={s.len}>
          <s.C />
        </TransitionSeries.Sequence>
      );
      if (i === 0) return [seq];
      return [
        <TransitionSeries.Transition
          key={`t-${s.id}`}
          timing={linearTiming({ durationInFrames: T })}
          presentation={focusPull({ blur: 12 })}
        />,
        seq,
      ];
    })}
  </TransitionSeries>
);

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="LedgerProofDemo" component={Demo} durationInFrames={TOTAL} fps={FPS} width={1920} height={1080} />
    {SCENES.map((s) => (
      <Composition key={s.id} id={`scene-${s.id}`} component={s.C} durationInFrames={s.len} fps={FPS} width={1920} height={1080} />
    ))}
  </>
);
