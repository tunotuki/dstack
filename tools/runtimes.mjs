// dstack ships to Claude Code only. This module keeps the few pieces of the
// upstream multi-runtime table that the Claude Code build still needs.

// poteto-mode's Platform Adaptation sentence.
export const PLATFORM_ADAPTATION_OPEN = "These skills use Claude Code tool names";

export function platformAdaptation() {
  return (
    `${PLATFORM_ADAPTATION_OPEN} (the \`Skill\` tool, the \`Agent\` tool, \`AskUserQuestion\`) and the Claude model names ` +
    "the `Agent` tool accepts, as each Models section lists them."
  );
}

// The SessionStart hook's statusMessage.
export const SESSION_START_STATUS = "Loading dstack routing";

// The skills that dispatch on role models, sorted.
export const roleSkills = (models) => [...new Set(models.roles.map((r) => r.skill))].sort();
