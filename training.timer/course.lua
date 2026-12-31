-- Local inputs key, config and menu come from the trusted loader. No loadstring.
local old = rawget(_G, key)
if old then return old.read() end
local function pilot()
  local u = Unit.getByName(config.unit)
  if not u or not u:isExist() or not u:isActive() or u:getLife() <= 0
    or not u:getPlayerName() or u:getTypeName() ~= config.aircraft then return end
  local group = u:getGroup()
  if group and group:getName() == config.group then return u, group:getID() end
end
local initial, gid = pilot()
if not initial then return {state="no_player"} end
local state = {state="ready", installation=config.installation, group_id=gid, history={}, round=0, missed=0}
local api, paths, scheduled, current, last, playerId, disabled = {}, {}, nil, nil, nil, nil, false
local function say(message)
  trigger.action.outTextForGroup(gid, message, 6, false)
end
local function finish(reason, at)
  if not current then return end
  current.reason = reason
  current.ended = at
  if reason == "finished" then current.seconds = at - current.started end
  table.insert(state.history, current)
  if #state.history > 16 then
    table.remove(state.history, 1)
    state.missed = state.missed + 1
  end
  current, state.current, last, playerId = nil, nil, nil, nil
  state.state = reason
  if reason=="finished" then
    if config.flag then trigger.action.setUserFlag(config.flag,state.round) end
    say(string.format("Finish  %.2f s", state.history[#state.history].seconds))
  else
    say("Timer stopped  "..reason)
  end
end

-- Intersection of the segment with a finite vertical cylinder.
-- Return the fractional first entry, including a through-crossing between samples.
local function entry(a, b, gate)
  local x,z = a.x-gate.x,a.z-gate.z
  local dx,dz,dy = b.x-a.x,b.z-a.z,b.y-a.y
  local aa,bb,cc = dx*dx+dz*dz, x*dx+z*dz, x*x+z*z-gate.radius*gate.radius
  if cc<=0 and a.y>=gate.low and a.y<=gate.high then return end
  local lo,hi = 0,1
  if aa==0 then
    if cc>0 then return end
  else
    local d = bb*bb-aa*cc
    if d<0 then return end
    lo,hi = math.max(lo,(-bb-math.sqrt(d))/aa),math.min(hi,(-bb+math.sqrt(d))/aa)
  end
  if dy==0 then
    if a.y<gate.low or a.y>gate.high then return end
  else
    local l,h = (gate.low-a.y)/dy, (gate.high-a.y)/dy
    lo,hi = math.max(lo,math.min(l,h)), math.min(hi,math.max(l,h))
  end
  if lo<=hi then return lo end
end
local function guidance()
  local u,g=pilot()
  if not u or g~=gid or disabled then return end
  local p=u:getPoint()
  local index=current and current.next_gate or 1
  local gate=config.gates[index]
  local dx,dz=gate.x-p.x,gate.z-p.z
  local heading=(math.deg(math.atan2(dz,dx))+360)%360
  say(string.format("Virtual gate %d/%d | grid %03.0f deg | %.1f km | %.0f-%.0f m MSL | radius %.0f m",
    index,#config.gates,heading,math.sqrt(dx*dx+dz*dz)/1000,gate.low,gate.high,gate.radius))
end
local function start()
  if disabled or current then return end
  local u,g = pilot()
  if not u or g~=gid then return end
  local t = timer.getTime()
  local pos = u:getPoint()
  for _,gate in ipairs(config.gates) do
    if (pos.x-gate.x)^2+(pos.z-gate.z)^2<=gate.radius^2 and
      pos.y>=gate.low and pos.y<=gate.high then
      say("Leave all gates before starting.")
      return
    end
  end
  state.round = state.round+1
  current = {started=t, round=state.round, splits={}, next_gate=1}
  last, playerId = {pos=pos,t=t},u:getID()
  state.state,state.current = "running", current
  guidance()
end
local function tick()
  if disabled then return end
  local t = timer.getTime()
  if current then
    local u,g = pilot()
    if not u or g~=gid or u:getID()~=playerId then
      finish("pilot_changed",t)
    elseif t-last.t>0.5 or t<last.t then
      finish("sample_gap",t)
    else
      local p = u:getPoint()
      local hits = {}
      for i=current.next_gate,#config.gates do
        local fraction = entry(last.pos,p,config.gates[i])
        if fraction then table.insert(hits,{gate=i,at=last.t+(t-last.t)*fraction}) end
      end
      table.sort(hits,function(a,b) return a.at<b.at end)
      for _,hit in ipairs(hits) do
        if hit.gate~=current.next_gate then
          finish("out_of_order",hit.at)
          break
        end
        table.insert(current.splits,hit.at-current.started)
        if hit.gate==#config.gates then
          finish("finished",hit.at)
          break
        end
        current.next_gate = current.next_gate+1
        guidance()
      end
      if current then last={pos=p,t=t} end
    end
  end
  return t+0.05
end
local events = {}
function events:onEvent(event)
  if not current or not event.initiator then return end
  local e = world.event
  if event.id==e.S_EVENT_BIRTH or event.id==e.S_EVENT_PLAYER_LEAVE_UNIT
    or event.id==e.S_EVENT_CRASH or event.id==e.S_EVENT_EJECTION or event.id==e.S_EVENT_DEAD then
    local ok,name = pcall(function() return event.initiator:getName() end)
    if ok and name==config.unit then finish("pilot_changed",timer.getTime()) end
  end
end
function api.read() return state end
function api.stop(retain)
  if state.ended then
    if not retain then _G[key]=nil end
    return state
  end
  disabled = true
  if current then finish("cancelled",timer.getTime()) end
  if scheduled then timer.removeFunction(scheduled) end
  world.removeEventHandler(events)
  for _,path in ipairs(paths) do missionCommands.removeItemForGroup(gid,path) end
  if config.flag then trigger.action.setUserFlag(config.flag,0) end
  state.ended = true
  if not retain then _G[key]=nil end
  return state
end
_G[key] = api
world.addEventHandler(events)
scheduled = timer.scheduleFunction(function()
  local ok,nextTime = pcall(tick)
  if ok then return nextTime end
  state.state="timer_error"
  disabled = true
  if current then finish("timer_error",timer.getTime()) end
end, {}, timer.getTime()+0.05)
paths[1] = missionCommands.addCommandForGroup(gid,"Start timing",menu,start)
paths[2] = missionCommands.addCommandForGroup(gid,"Cancel timing",menu,function()
  finish("cancelled",timer.getTime())
end)
paths[3] = missionCommands.addCommandForGroup(gid,"End challenge",menu,function() api.stop(true) end)
paths[4] = missionCommands.addCommandForGroup(gid,"Next gate info",menu,guidance)
return api.read()
