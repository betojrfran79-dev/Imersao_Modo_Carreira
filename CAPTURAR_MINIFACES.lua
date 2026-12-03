-- ==============================================================================
-- 📸 FC CAREER VAULT & SIGA LA PELOTA - CAPTURA DE MINIFACES (LIVE EDITOR)
-- Total de Atletas Selecionados: 1
-- Destino das Minifaces (.dds): C:/FC 26 Live Editor/mods/legacy/data/ui/imgAssets/heads/
-- ==============================================================================

if not IsInCM() then
    MessageBox("⚠️ MODO CARREIRA NÃO DETECTADO", "Por favor, carregue o seu Save no Modo Carreira antes de executar a captura de minifaces!")
    return
end

local DIR_HEADS = "C:/FC 26 Live Editor/mods/legacy/data/ui/imgAssets/heads/"

local player_ids = { 315063 }
local added_count = 0

PlayerCaptureSetOutputDirectory(DIR_HEADS)
PlayerCaptureSetCamera(1)
PlayerCaptureSetSize(256, 256)
PlayerCaptureSetType(1)

for i=1, #player_ids do
    local pid = player_ids[i]
    local tid = GetTeamIdFromPlayerId(pid) or 0
    PlayerCaptureAddPlayer(pid, tid, false)
    added_count = added_count + 1
end

if added_count > 0 then
    PlayerCaptureStart()
    MessageBox("✅ CAPTURA INICIADA", "Captura de " .. tostring(added_count) .. " minifaces iniciada com sucesso!\n\nAs imagens estão sendo salvas em formato .dds na pasta:\n" .. DIR_HEADS .. "\n\nO jogo e o Imersão Modo Carreira exibirão os rostos atualizados!")
else
    MessageBox("ℹ️ INFORMAÇÃO", "Nenhum atleta selecionado para captura.")
end
