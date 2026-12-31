---
name: srs
description: Send a short SRS announcement to a checked frequency with group text fallback.
---

Read the current player's group ID, side and tuned frequency. Check the exact visible listeners with
`addons run` using `{"id":"voice.srs","command":"clients"}`. Supply hertz, plain text and a group ID for fallback. A radio
transmission can reach other listeners on the same side and channel. Obtain pilot consent before sending.
Compare the returned duration, mission TTS event and pilot confirmation separately. If dispatch timed
out, query live state and logs before considering another request. On takeover stop sending. Report any unconfirmed delivery. Never replay it automatically.
