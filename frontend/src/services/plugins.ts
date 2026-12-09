import { apiFetch } from "../api/client";

export interface PluginInfo {
  plugin_id: string;
  plugin_version: string;
  contract_version: string;
  contract_compatible: boolean;
  state: string;
}

export interface CatalogueEntry {
  slug: string;
  name: string;
  description: string;
  is_available: boolean;
  plugin: PluginInfo | null;
}

export interface PluginHealth {
  status: string;
  message: string;
}

export interface PluginDetail {
  plugin_id: string;
  name: string;
  description: string;
  provider: string;
  strategy_slug: string;
  plugin_version: string;
  strategy_version: string;
  contract_version: string;
  platform_contract_version: string;
  contract_compatible: boolean;
  state: string;
  capabilities: string[];
  required_interfaces: string[];
  optional_capabilities: string[];
  health: PluginHealth;
}

export interface ConfigSchema {
  plugin_id: string;
  config_schema: Record<string, unknown>;
  required: string[];
}

export function listCatalogue(): Promise<CatalogueEntry[]> {
  return apiFetch<CatalogueEntry[]>("/api/v1/strategies/");
}

export function getPlugin(pluginId: string): Promise<PluginDetail> {
  return apiFetch<PluginDetail>(`/api/v1/plugins/${pluginId}/`);
}

export function getPluginSchema(pluginId: string): Promise<ConfigSchema> {
  return apiFetch<ConfigSchema>(`/api/v1/plugins/${pluginId}/schema/`);
}
