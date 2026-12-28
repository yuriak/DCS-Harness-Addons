-- The loader supplies config. Do not send object references across Eval.
local function inspect(name, group, kind)
  local u=Unit.getByName(name)
  if not u or not u:isExist() then return {found=false} end
  local g=u:getGroup()
  if not g or g:getName()~=group or u:getTypeName()~=kind then
    return {found=true, mismatch=true}
  end
  local value={found=true, id=u:getID(), group_id=g:getID(),active=u:isActive(),
               occupied=u:getPlayerName()~=nil,side=u:getCoalition()}
  if value.active then
    local p,v=u:getPoint(),u:getVelocity()
    value.x,value.z,value.altitude=p.x,p.z,p.y
    value.alive=u:getLife()>0
    value.speed=math.sqrt(v.x^2+v.y^2+v.z^2)
    value.airborne=u:inAir()
  end
  return value
end
local player=inspect(config.player_unit,config.player,config.player_type)
local reserve=inspect(config.reserve_unit,config.reserve,config.reserve_type)
local observation={player=player,reserve=reserve,t=timer.getTime()}
