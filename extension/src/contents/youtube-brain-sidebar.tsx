import type { PlasmoCSConfig } from "plasmo"

import { Sidebar } from "~components/Sidebar"
import cssText from "data-text:~styles/sidebar.css"

export const config: PlasmoCSConfig = {
  matches: ["https://www.youtube.com/*"],
  all_frames: false
}

export const getStyle = () => {
  const style = document.createElement("style")
  style.textContent = cssText
  return style
}

export const getShadowHostId = () => "youtube-brain-sidebar"

export default Sidebar
