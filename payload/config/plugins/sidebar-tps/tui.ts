import { createComponent } from "solid-js"
import { Plugin } from "@opencode/plugin/tui"
import { TokenRate } from "./view"

export default Plugin.define({
  id: "sidebar-tps",
  setup(context) {
    return context.ui.slot({
      append: "sidebar.footer",
      render: (props) => createComponent(TokenRate, { sessionID: props.sessionID }),
    })
  },
})