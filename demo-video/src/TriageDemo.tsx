import React from "react";
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

const BG = "#0d1117";
const PANEL = "#161b22";
const GREEN = "#3fb950";
const AMBER = "#d29922";
const RED = "#f85149";
const TEXT = "#e6edf3";
const MUTED = "#8b949e";
const BLUE = "#58a6ff";

const mono = (size: number, color: string = TEXT, weight = 400) => ({
  fontFamily: "'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace",
  fontSize: size,
  color,
  fontWeight: weight,
  lineHeight: 1.5,
});

function Scene({
  children,
  from,
  to,
}: {
  children: React.ReactNode;
  from: number;
  to: number;
}) {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [from, from + 12, to - 12, to], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return (
    <AbsoluteFill
      style={{
        backgroundColor: BG,
        opacity,
        justifyContent: "center",
        alignItems: "center",
        padding: 70,
      }}
    >
      {children}
    </AbsoluteFill>
  );
}

function Terminal({
  lines,
  width = 1060,
}: {
  lines: { text: string; color?: string }[];
  width?: number;
}) {
  return (
    <div
      style={{
        backgroundColor: PANEL,
        borderRadius: 12,
        border: "1px solid #30363d",
        padding: "22px 26px",
        width,
        boxShadow: "0 18px 50px rgba(0,0,0,0.5)",
      }}
    >
      {lines.map((line, i) => (
        <div key={i} style={mono(21, line.color ?? TEXT)}>
          {line.text}
        </div>
      ))}
    </div>
  );
}

function Badge({ text, color }: { text: string; color: string }) {
  return (
    <span
      style={{
        ...mono(17, color, 700),
        border: `1.5px solid ${color}`,
        borderRadius: 20,
        padding: "3px 12px",
        marginLeft: 12,
      }}
    >
      {text}
    </span>
  );
}

const FPS = 30;

export const TriageDemo: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const titleScale = spring({ frame, fps: FPS, config: { damping: 14 } });

  return (
    <AbsoluteFill style={{ backgroundColor: BG }}>
      {/* 1 — Title (0–6s) */}
      <Scene from={0} to={6 * FPS}>
        <div style={{ textAlign: "center" }}>
          <div
            style={{
              ...mono(84, TEXT, 800),
              transform: `scale(${titleScale})`,
              letterSpacing: -2,
            }}
          >
            TriageMate
          </div>
          <div style={{ ...mono(28, MUTED), marginTop: 18 }}>
            GitHub Issue Triage Agent — built with the OpenMinion 0.1 Python SDK
          </div>
          <div style={{ ...mono(24, BLUE, 700), marginTop: 26 }}>
            Cortensor Hackathon #5 · DoraHacks 2418
          </div>
        </div>
      </Scene>

      {/* 2 — The command (6–18s) */}
      <Scene from={6 * FPS} to={18 * FPS}>
        <div>
          <div style={{ ...mono(26, MUTED), marginBottom: 22 }}>
            One command triages a whole repo:
          </div>
          <Terminal
            lines={[
              { text: "$ python triagemate.py OpenMinion/openminion \\", color: GREEN },
              { text: "    --limit 8 --auto-approve yes", color: GREEN },
              { text: "" },
              { text: "[triage] repo=OpenMinion/openminion limit=8", color: MUTED },
              { text: "[triage] model=nvidia/nemotron-3-ultra-550b-a55b:free", color: MUTED },
            ]}
          />
        </div>
      </Scene>

      {/* 3 — Tools (18–38s) */}
      <Scene from={18 * FPS} to={38 * FPS}>
        <div style={{ width: 1060 }}>
          <div style={{ ...mono(26, MUTED), marginBottom: 22 }}>
            Three tools, one turn — the model reasons, code fetches the facts:
          </div>
          {[
            { name: "list_open_issues", scope: "READ_ONLY", desc: "newest open issues — pull requests filtered out" },
            { name: "fetch_issue_details", scope: "READ_ONLY", desc: "full bodies + first comments, one call" },
            { name: "write_triage_brief", scope: "WRITE_SAFE · dangerous", desc: "writes the brief — needs human approval" },
          ].map((t, i) => {
            const appear = 18 * FPS + 8 + i * 55;
            const o = interpolate(frame, [appear, appear + 12], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            });
            return (
              <div
                key={t.name}
                style={{
                  opacity: o,
                  backgroundColor: PANEL,
                  border: "1px solid #30363d",
                  borderRadius: 12,
                  padding: "18px 24px",
                  marginBottom: 16,
                }}
              >
                <span style={mono(24, TEXT, 700)}>{t.name}</span>
                <Badge text={t.scope} color={t.name.startsWith("write") ? AMBER : GREEN} />
                <div style={{ ...mono(20, MUTED), marginTop: 6 }}>{t.desc}</div>
              </div>
            );
          })}
          <div style={{ ...mono(22, GREEN), marginTop: 8 }}>
            → 8 issues fetched from the GitHub API, unauthenticated
          </div>
        </div>
      </Scene>

      {/* 4 — Approval gate (38–52s) */}
      <Scene from={38 * FPS} to={52 * FPS}>
        <div>
          <div style={{ ...mono(26, MUTED), marginBottom: 22 }}>
            The only write goes through the human approval gate:
          </div>
          <Terminal
            lines={[
              { text: "[approval] auto-approved write_triage_brief", color: AMBER },
              { text: "           (call-9f24e8e4-83c8-42d8-806c-91f444238820)", color: MUTED },
              { text: "" },
              { text: "WROTE triage-brief-OpenMinion-openminion-20261127.md", color: GREEN },
              { text: "      (5,570 bytes)", color: GREEN },
            ]}
          />
          <div style={{ ...mono(22, MUTED), marginTop: 20 }}>
            Default mode asks interactively — auto-approve is demo/CI only.
          </div>
        </div>
      </Scene>

      {/* 5 — The brief (52–70s) */}
      <Scene from={52 * FPS} to={70 * FPS}>
        <div style={{ width: 1060 }}>
          <div style={{ ...mono(26, MUTED), marginBottom: 22 }}>
            The brief it wrote — real verdicts from the real run:
          </div>
          <Terminal
            lines={[
              { text: "| #   | Issue (short)                        | Type     | Severity |", color: MUTED },
              { text: "| 891 | session timeline + /timeline slash | feature  | low      |" },
              { text: "| 889 | turn timeout → tool recovery crash | bug      | high     |", color: RED },
              { text: "| 888 | streaming crash, delta.content null| bug      | high     |", color: RED },
              { text: "| 887 | schema validation too strict       | bug      | medium   |", color: AMBER },
              { text: "| 884 | session list shows stale sessions  | bug      | low      |" },
              { text: "| 883 | how to run with local Ollama?      | question | low      |" },
            ]}
          />
        </div>
      </Scene>

      {/* 6 — Verifier twist (70–86s) */}
      <Scene from={70 * FPS} to={86 * FPS}>
        <div style={{ width: 1060 }}>
          <div style={{ ...mono(26, MUTED), marginBottom: 22 }}>
            Then the deterministic verifier checked the brief — and caught it:
          </div>
          <Terminal
            lines={[
              { text: "verdict coverage mismatch:", color: RED },
              { text: "  brief has [883, 884, 885, 886, 887, 888, 889, 891]", color: RED },
              { text: "  repo has   [881, 882, 883, 884, 887, 888, 889, 891]", color: GREEN },
              { text: "" },
              { text: "#885 / #886 are PULL REQUESTS, not issues.", color: AMBER },
              { text: "The model completed the sequence 883–891 and", color: TEXT },
              { text: "invented titles for them. The verifier caught it.", color: TEXT },
            ]}
          />
        </div>
      </Scene>

      {/* 7 — Stats + outro (86–100s) */}
      <Scene from={86 * FPS} to={durationInFrames}>
        <div style={{ textAlign: "center" }}>
          <div style={{ ...mono(30, TEXT, 700) }}>
            10 LLM calls · 159,613 ms · 8 unit tests pass
          </div>
          <div style={{ ...mono(24, MUTED), marginTop: 16 }}>
            Facts from code, reasoning from the model, a human in front of
            anything that writes.
          </div>
          <div style={{ ...mono(24, BLUE, 700), marginTop: 26 }}>
            github.com/koomboecha/triagemate
          </div>
          <div style={{ ...mono(18, MUTED), marginTop: 30 }}>
            Rendered reconstruction of the real run on 2026-11-27.
            Terminal text is verbatim from the actual run log.
          </div>
        </div>
      </Scene>
    </AbsoluteFill>
  );
};
