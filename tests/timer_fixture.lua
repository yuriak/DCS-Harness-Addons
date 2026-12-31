-- Only used by the explicitly selected offline suite. No DCS dependencies.
local now, name, point, scheduled, listener, commands = 10, "Pilot", {x=0,y=100,z=0}, nil, nil, {}
local group = {getName=function() return "Course" end, getID=function() return 5 end}
local unit = {
  isExist=function() return true end, isActive=function() return true end, getLife=function() return 5 end,
  getPlayerName=function() return name end, getTypeName=function() return "Su-25T" end,
  getID=function() return 9 end, getGroup=function() return group end, getPoint=function() return point end,
  getName=function() return "Lead" end
}
Unit={getByName=function(n) assert(n=="Lead") return unit end}
local flags, finishes = {}, 0
local cue
trigger={action={
  outTextForGroup=function(id,message)
    assert(id==5)
    cue = message
    if message:match("^Finish") then finishes=finishes+1 end
  end,
  setUserFlag=function(flag,n)
    assert(flag=="fixture")
    table.insert(flags,n)
  end
}}
timer={
  getTime=function() return now end,
  scheduleFunction=function(fn) scheduled=fn return 1 end,
  removeFunction=function(id) assert(id==1) scheduled=nil end
}
world={
  event={S_EVENT_BIRTH=15,S_EVENT_PLAYER_LEAVE_UNIT=21,S_EVENT_EJECTION=6,S_EVENT_DEAD=8,S_EVENT_CRASH=5},
  addEventHandler=function(h) listener=h end,
  removeEventHandler=function(h) assert(listener==h) listener=nil end
}
missionCommands={
  addCommandForGroup=function(id,label,path,fn) assert(id==5 and path[1]=="DCS-Harness") commands[label]=fn return {label} end,
  removeItemForGroup=function(id,path) assert(id==5) commands[path[1]]=nil end
}
config={flag="fixture",installation="offline",unit="Lead",group="Course",aircraft="Su-25T",gates={
  {x=5,z=0,radius=1,low=80,high=120},
  {x=10,z=0,radius=1,low=80,high=120}
}}
key="demo"
menu={"DCS-Harness","demo"}
local state=dofile(arg[1])
local function move(x,z,dt,y)
  now=now+dt
  point={x=x,z=z,y=y or 100}
  assert(scheduled())
end
local function start()
  point={x=0,z=0,y=100}
  commands["Start timing"]()
  assert(state.state=="running")
end
assert(state.state=="ready")
commands["Next gate info"]()
assert(cue:match("Virtual gate 1/2") and cue:match("80%-120 m MSL"))
start()
commands["Start timing"]() -- duplicate click while running
assert(state.round==1)
move(0,0,0) -- paused simulation
assert(state.current.started==now and #state.current.splits==0)
move(6.5,0,.1) -- pass gate 1 between observations
move(3,0,.1)
move(6,0,.1)
assert(#state.current.splits==1)
move(12,0,.1)
assert(state.state=="finished")
assert(math.abs(state.history[1].seconds-0.35)<1e-6)
assert(flags[1]==1 and #flags==1 and finishes==1)
if arg[2]=="readback" then
  commands["End challenge"]()
  local saved=_G[key].read()
  local r=saved.history[1]
  assert(saved.ended and not listener and not scheduled and not next(commands))
  assert(flags[2]==0 and #flags==2 and finishes==1 and #saved.history==1)
  print(string.format('{"state":"%s","ended":true,"installation":"%s","group_id":%d,"history":[{"round":%d,"reason":"%s","seconds":%.8f,"splits":[%.8f,%.8f],"ended":%.8f}]}',
    saved.state,saved.installation,saved.group_id,r.round,r.reason,r.seconds,r.splits[1],r.splits[2],r.ended))
  _G[key].stop()
  assert(not _G[key])
  return
end
start()
move(5,0,.1,200)
move(10,0,.1)
assert(state.state=="out_of_order")
start()
move(2,0,.8)
assert(state.state=="sample_gap")
start()
listener:onEvent({id=15,initiator=unit})
assert(state.state=="pilot_changed")
start()
name=nil
move(1,0,.1)
assert(state.state=="pilot_changed")
name="Pilot"
start()
commands["Cancel timing"]()
assert(state.state=="cancelled")
for i=1,17 do start() commands["Cancel timing"]() end
assert(#state.history==16 and state.missed==7 and #flags==1 and finishes==1)
commands["End challenge"]()
assert(_G[key].read().ended and not listener and not scheduled and not next(commands))
_G[key].stop()
assert(not _G[key])
