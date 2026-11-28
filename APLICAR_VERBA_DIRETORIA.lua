-- ============================================================================
-- IMERSAO MODO CARREIRA - EA SPORTS FC 26 (LIVE EDITOR F9)
-- SCRIPT DE INJECAO ORCAMENTARIA OFICIAL DA DIRETORIA & PATROCINADORES
-- Evento: Aporte Complementar 2ª Parcela: Samsung ($7.1M) + Unimed ($2.385M)
-- Clube:  Madureira (ID: 112810)
-- Valor:  +$ 9485000
-- Chave:  SPONS_MID_COMPLEMENTAR_2026_SAMSUNG_UNIMED
-- ============================================================================

local EVENT_KEY = "SPONS_MID_COMPLEMENTAR_2026_SAMSUNG_UNIMED"
local TARGET_TEAM_ID = 112810
local AMOUNT_DELTA = 9485000

if not _G.CAREER_VAULT_APPLIED_EVENTS then
    _G.CAREER_VAULT_APPLIED_EVENTS = {}
end

if _G.CAREER_VAULT_APPLIED_EVENTS[EVENT_KEY] then
    local msg_dup = "[Diretoria] Este aporte (" .. EVENT_KEY .. ") ja foi aplicado nesta sessao do jogo!"
    if LOGGER and LOGGER.LogWarning then LOGGER:LogWarning(msg_dup) else print(msg_dup) end
    return
end

local get_budget_fn = GetUserTransferBudget or GetTransferBudget
local set_budget_fn = SetUserTransferBudget or SetTransferBudget

if type(get_budget_fn) ~= "function" or type(set_budget_fn) ~= "function" then
    local msg_err = "[Diretoria] ERRO: Abra o seu save do Modo Carreira antes de rodar este script!"
    if LOGGER and LOGGER.LogError then LOGGER:LogError(msg_err) else print(msg_err) end
    return
end

local ok_cur, saldo_atual = pcall(get_budget_fn)
if not ok_cur or not saldo_atual then
    local msg_err2 = "[Diretoria] Nao foi possivel ler o orcamento atual. Certifique-se de estar dentro do menu da carreira."
    if LOGGER and LOGGER.LogError then LOGGER:LogError(msg_err2) else print(msg_err2) end
    return
end

local novo_saldo = math.max(0, math.floor(tonumber(saldo_atual) + AMOUNT_DELTA))
local ok_set = pcall(set_budget_fn, novo_saldo)

if ok_set then
    _G.CAREER_VAULT_APPLIED_EVENTS[EVENT_KEY] = true
    local msg_ok = string.format("[Diretoria %s] Aporte '%s' APLICADO! Orcamento: $%d -> $%d", "Madureira", "Aporte Complementar 2ª Parcela: Samsung ($7.1M) + Unimed ($2.385M)", math.floor(saldo_atual), novo_saldo)
    if LOGGER and LOGGER.LogInfo then LOGGER:LogInfo(msg_ok) else print(msg_ok) end
else
    local msg_fail = "[Diretoria] Falha ao gravar o novo orcamento via SetUserTransferBudget."
    if LOGGER and LOGGER.LogError then LOGGER:LogError(msg_fail) else print(msg_fail) end
end
