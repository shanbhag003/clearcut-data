// Sets the set designer wrote for the reel being rendered. The pipeline rewrites this file and adds one
// .tsx per set before a render, then puts this empty version back afterwards.
import type React from "react";
import type { WorldProps } from "../worlds";

export const SETS: Record<string, React.FC<WorldProps>> = {};
