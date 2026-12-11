#!/usr/bin/env node
import { launch } from "./launch.mjs";
launch([...process.argv.slice(2), "mcp"]);
