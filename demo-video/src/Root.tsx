import React from "react";
import { Composition } from "remotion";
import { TriageDemo } from "./TriageDemo";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="TriageDemo"
      component={TriageDemo}
      durationInFrames={100 * 30}
      fps={30}
      width={1280}
      height={720}
    />
  );
};
