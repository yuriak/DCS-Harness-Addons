# DSH integration · Windows and WSL

Use the skill in this package with the DSH project filesystem skill loader. From the Core root, copy the reviewed `addons/agent.dsh/skills/dcs-flight` folder into a fresh `.dsh/skills/dcs-flight` location, or ask the client to read the guide with Core's addons read command. Do not overwrite an existing skill. Remove only the new folder to disconnect discovery. Keep the native client and the Core checkout on the same OS.

The client uses the normal CLI with a passive inbox. No account, gateway, hook, busy interruption or idle wake is configured by this package. It cannot begin a turn after the host stops waiting. Windows and WSL client behavior is unverified.
