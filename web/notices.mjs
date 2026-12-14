import {readFileSync, writeFileSync} from "node:fs"

const notices = ["react", "react-dom", "scheduler", "lucide-react", "three"].map(name => {
  const license = readFileSync("node_modules/" + name + "/LICENSE", "utf8")
  return name + "\n\n" + license
})
writeFileSync("dist/notices.txt", notices.join("\n\n"))
