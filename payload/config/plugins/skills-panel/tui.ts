import { createComponent } from "solid-js"
import { Plugin } from "@opencode/plugin/tui"
import { SkillsPanel } from "./view"

export default Plugin.define({
  id: "skills-panel",
  setup(context) {
    // Appended to sidebar.content so this lands directly under the MCP block,
    // which is the built-in "skills" MCP entry the user expands from.
    return context.ui.slot({
      append: "sidebar.content",
      render: (props) => createComponent(SkillsPanel, { sessionID: props.sessionID }),
    })
  },
})