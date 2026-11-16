// Draws a reel's world: a set written for this reel if there is one, else one of the shared worlds.
// If a set is missing or throws, the shared world named as its fallback is drawn instead, so a reel never breaks.
import React from "react";
import { SETS } from "../sets";
import { WORLDS, type WorldProps } from "./index";

class Guard extends React.Component<{ fallback: React.ReactNode; children: React.ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}

export const hasWorld = (world?: string, fallback?: string) => Boolean((world && (SETS[world] || WORLDS[world])) || (fallback && WORLDS[fallback]));

export const WorldView: React.FC<WorldProps & { world?: string; fallback?: string }> = ({ world, fallback, ...props }) => {
  const Backup = fallback ? WORLDS[fallback] : undefined;
  const backup = Backup ? <Backup {...props} /> : null;
  const Set = world ? SETS[world] : undefined;
  if (Set) return <Guard fallback={backup}><Set {...props} /></Guard>;
  const World = world ? WORLDS[world] : undefined;
  return World ? <World {...props} /> : backup;
};
