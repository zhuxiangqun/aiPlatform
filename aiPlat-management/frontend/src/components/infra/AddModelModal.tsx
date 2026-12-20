import React, { useEffect, useMemo, useState } from 'react';

import { modelApi, type Provider, type Model } from '../../services';
import { Alert, Button, Input, Modal, Select, Textarea, toast } from '../ui';

type CatalogModel = {
  name: string;
  display: string;
  type: string;
  description?: string;
  tags?: string[];
  capabilities?: string[];
  temperature: number;
  max_tokens: number;
  top_p: number;
};

const CUSTOM_MODEL = '__custom__';

const CAPABILITY_OPTIONS = [
  'chat',
  'reasoning',
  'function_call',
  'json_mode',
  'vision',
  'code',
  'embedding',
  'ocr',
  'doc-parser',
  'audio',
] as const;

interface AddModelModalProps {
  open: boolean;
  onClose: () => void;
  onSuccess: () => void;
  providers: Provider[];
  editingModel?: Model | null;
}

const AddModelModal: React.FC<AddModelModalProps> = ({ open, onClose, onSuccess, providers, editingModel }) => {
  const [loading, setLoading] = useState(false);
  const [testLoading, setTestLoading] = useState(false);
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null);

  const [provider, setProvider] = useState('');
  const [name, setName] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [type, setType] = useState<'chat' | 'embedding' | 'rerank'>('chat');
  const [description, setDescription] = useState('');
  const [tags, setTags] = useState('');
  const [capabilities, setCapabilities] = useState<string[]>([]);

  const [baseUrl, setBaseUrl] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [temperature, setTemperature] = useState('0.7');
  const [maxTokens, setMaxTokens] = useState('2048');
  const [topP, setTopP] = useState('1.0');

  const isConfigModel = editingModel?.source === 'config';

  const providerOptions = useMemo(
    () => providers.map((p) => ({ value: p.id, label: `${p.name}${p.requires_api_key ? ' (需要 API Key)' : ''}` })),
    [providers]
  );
  const selectedProviderInfo = useMemo(() => providers.find((p) => p.id === provider), [providers, provider]);

  // Provider-level base config
  const PROVIDER_BASE: Record<string, { baseUrl: string }> = {
    deepseek: { baseUrl: 'https://api.deepseek.com/v1' },
    openai_compatible: { baseUrl: 'https://api.deepseek.com/v1' },
    openai: { baseUrl: 'https://api.openai.com/v1' },
    anthropic: { baseUrl: 'https://api.anthropic.com/v1' },
    qwen: { baseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1' },
    openrouter: { baseUrl: 'https://openrouter.ai/api/v1' },
    groq: { baseUrl: 'https://api.groq.com/openai/v1' },
    mistral: { baseUrl: 'https://api.mistral.ai/v1' },
    ollama: { baseUrl: 'http://localhost:11434/v1' },
    local: { baseUrl: 'http://localhost:11434/v1' },
  };

  // Dynamic model catalog from backend
  const [providerModels, setProviderModels] = useState<Record<string, CatalogModel[]>>({});
  const [catalogLoaded, setCatalogLoaded] = useState(false);
  const modelsForProvider = providerModels[provider] || [];
  const modelOptions = useMemo(
    () => [
      ...modelsForProvider.map((m) => ({ value: m.name, label: m.display || m.name })),
      { value: CUSTOM_MODEL, label: '自定义（手动填写）' },
    ],
    [modelsForProvider]
  );
  const [selectedModel, setSelectedModel] = useState('');

  const applyCatalogModel = (model: CatalogModel) => {
    setName(model.name);
    setDisplayName(model.display || model.name);
    setType((model.type || 'chat') as 'chat' | 'embedding' | 'rerank');
    setDescription(model.description || '');
    setTags(Array.isArray(model.tags) ? model.tags.join(', ') : '');
    setCapabilities(Array.isArray(model.capabilities) ? model.capabilities.map(String) : []);
    setTemperature(String(model.temperature ?? 0.7));
    setMaxTokens(String(model.max_tokens ?? 2048));
    setTopP(String(model.top_p ?? 1.0));
  };

  // Load dynamic model catalog from backend (optional — edit must not wait on it).
  useEffect(() => {
    let cancelled = false;
    modelApi
      .getProviderModels()
      .then((data) => {
        if (cancelled) return;
        if (data.providers) setProviderModels(data.providers as Record<string, CatalogModel[]>);
        setCatalogLoaded(true);
        // best-effort：打开添加模型时顺带补齐 discovered 能力画像
        void modelApi.ensureCapabilityProfiles().catch(() => undefined);
      })
      .catch(() => {
        if (!cancelled) setCatalogLoaded(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Initialize form on open (editing → pre-fill, new → reset).
  useEffect(() => {
    if (!open) return;
    if (editingModel) {
      const pRaw = editingModel.provider || '';
      const p = pRaw === 'openai_compatible' ? 'openai' : pRaw;
      const catalogModels = providerModels[p] || providerModels[pRaw] || [];
      const catalog = catalogModels.find((m) => m.name === editingModel.name);
      const caps = Array.isArray(editingModel.capabilities)
        ? editingModel.capabilities.map(String).filter(Boolean)
        : [];
      setProvider(p);
      setSelectedModel(catalog ? catalog.name : CUSTOM_MODEL);
      setName(catalog ? catalog.name : editingModel.name || '');
      setDisplayName(catalog ? catalog.display : editingModel.displayName || editingModel.name || '');
      setType((catalog ? catalog.type : editingModel.type || 'chat') as 'chat' | 'embedding' | 'rerank');
      setDescription(editingModel.description || catalog?.description || '');
      setTags((editingModel.tags || catalog?.tags || []).join(', '));
      setCapabilities(caps.length ? caps : (catalog?.capabilities || []).map(String));
      setBaseUrl(
        editingModel.config?.baseUrl
        || PROVIDER_BASE[p]?.baseUrl
        || PROVIDER_BASE[pRaw]?.baseUrl
        || ''
      );
      setApiKey('');
      setTemperature(String(catalog?.temperature ?? editingModel.config?.temperature ?? 0.7));
      setMaxTokens(String(catalog?.max_tokens ?? editingModel.config?.maxTokens ?? 2048));
      setTopP(String(catalog?.top_p ?? editingModel.config?.topP ?? 1.0));
      setTestResult(null);
      return;
    }
    setTestResult(null);
    setProvider('');
    setSelectedModel('');
    setName('');
    setDisplayName('');
    setType('chat');
    setDescription('');
    setTags('');
    setCapabilities([]);
    setBaseUrl('');
    setApiKey('');
    setTemperature('0.7');
    setMaxTokens('2048');
    setTopP('1.0');
  }, [open, editingModel]);

  // Provider change → default baseUrl + auto-pick first catalog model (new only).
  useEffect(() => {
    if (!provider || !open) return;
    if (!editingModel?.config?.baseUrl) {
      const base = PROVIDER_BASE[provider];
      if (base) setBaseUrl(base.baseUrl);
    }
    if (editingModel) return;
    const models = providerModels[provider] || [];
    if (models.length > 0) {
      const first = models[0];
      setSelectedModel(first.name);
      applyCatalogModel(first);
    } else {
      setSelectedModel(CUSTOM_MODEL);
      setName('');
      setDisplayName('');
      setDescription('');
      setTags('');
      setCapabilities([]);
      setType('chat');
      setTemperature('0.7');
      setMaxTokens('2048');
      setTopP('1.0');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only react to provider / catalog / edit mode
  }, [provider, providerModels, editingModel, open]);

  // Catalog pick → fill identity + capabilities + params (new models only).
  useEffect(() => {
    if (editingModel || !open) return;
    if (!selectedModel || selectedModel === CUSTOM_MODEL) return;
    const model = (providerModels[provider] || []).find((m) => m.name === selectedModel);
    if (!model) return;
    applyCatalogModel(model);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedModel]);

  const handleTestConnectivity = async () => {
    if (!baseUrl.trim()) return toast.warning('请输入 baseUrl');
    setTestLoading(true);
    setTestResult(null);
    try {
      const url = new URL(baseUrl.trim());
      setTestResult({ success: true, message: `端点 ${url.host} 格式正确` });
      toast.success('端点格式正确');
    } catch {
      setTestResult({ success: false, message: '无效的 URL 格式' });
      toast.error('请输入有效的 URL');
    } finally {
      setTestLoading(false);
    }
  };

  const handleSubmit = async () => {
    if (!provider) return toast.error('请选择 Provider');
    if (!name.trim()) return toast.error('请输入模型 name');
    if (!displayName.trim()) return toast.error('请输入模型 displayName');
    if (!baseUrl.trim()) return toast.error('请输入 baseUrl');
    if (selectedProviderInfo?.requires_api_key && !apiKey.trim()) return toast.error('该 Provider 需要填写 API Key');

    setLoading(true);
    try {
      let resolvedAdapterId = '';
      const key = apiKey.trim();
      if (key) {
        try {
          const ar = await modelApi.createAdapter({
            name: name.trim(),
            provider: provider,
            api_key: key,
            api_base_url: baseUrl.trim(),
          });
          resolvedAdapterId = ar.adapter_id;
        } catch (e: any) {
          toast.error('创建 Adapter 失败: ' + (e?.message || String(e)));
          setLoading(false);
          return;
        }
      }

      const modelData = {
        name: name.trim(),
        displayName: displayName.trim(),
        type,
        provider,
        description,
        tags: tags.split(',').map((t) => t.trim()).filter(Boolean),
        capabilities,
        config: {
          baseUrl: baseUrl.trim(),
          adapterId: resolvedAdapterId || undefined,
          temperature: Number(temperature),
          maxTokens: Number(maxTokens),
          topP: Number(topP),
        },
      };

      await (editingModel
        ? modelApi.update(editingModel.id, modelData as any)
        : modelApi.add(modelData as any));
      toast.success(editingModel ? '模型已更新' : '模型添加成功');
      onSuccess();
      onClose();
    } catch (e: any) {
      toast.error(e?.message || '添加失败');
    } finally {
      setLoading(false);
    }
  };

  const showModelPicker = Boolean(provider) && !isConfigModel;
  const isCustom = selectedModel === CUSTOM_MODEL || modelsForProvider.length === 0;

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={editingModel ? (editingModel.source === 'config' ? '设置 API Key' : '编辑模型') : '添加模型'}
      width={760}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={loading}>取消</Button>
          <Button variant="primary" onClick={handleSubmit} loading={loading}>保存</Button>
        </>
      }
    >
      <form
        className="space-y-4"
        autoComplete="on"
        onSubmit={(e) => {
          e.preventDefault();
          void handleSubmit();
        }}
      >
        <Select label="Provider" value={provider} onChange={setProvider} options={providerOptions} placeholder="选择 Provider" disabled={isConfigModel} />

        {selectedProviderInfo && (
          <Alert type="info" title={selectedProviderInfo.name}>
            {selectedProviderInfo.requires_api_key ? '该 Provider 需要 API Key。在下方填写即可自动创建并绑定 Adapter。' : '该 Provider 不需要 API Key'}
          </Alert>
        )}

        {showModelPicker && (
          <>
            <Select
              label="选择模型"
              value={selectedModel}
              onChange={setSelectedModel}
              options={modelOptions}
              placeholder={catalogLoaded ? '选择模型' : '加载模型目录…'}
              disabled={!catalogLoaded && modelsForProvider.length === 0}
            />
            {catalogLoaded && modelsForProvider.length === 0 && (
              <Alert type="info" title="无预置目录">
                该 Provider 暂无预置模型列表，请手动填写下方 name / displayName / capabilities。
              </Alert>
            )}
          </>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Input
            label="name"
            value={name}
            onChange={(e: any) => setName(e.target.value)}
            placeholder="例如: gpt-4o-mini"
            disabled={isConfigModel || (!isCustom && Boolean(selectedModel))}
          />
          <Input
            label="displayName"
            value={displayName}
            onChange={(e: any) => setDisplayName(e.target.value)}
            placeholder="例如: GPT-4o Mini"
            disabled={isConfigModel}
          />
        </div>

        <Select
          label="type"
          value={type}
          onChange={(v) => setType(v as any)}
          disabled={isConfigModel}
          options={[
            { value: 'chat', label: 'chat' },
            { value: 'embedding', label: 'embedding' },
            { value: 'rerank', label: 'rerank' },
          ]}
        />

        <Textarea label="description" rows={3} value={description} onChange={(e: any) => setDescription(e.target.value)} disabled={isConfigModel} />
        <Input label="tags（逗号分隔）" value={tags} onChange={(e: any) => setTags(e.target.value)} placeholder="tag1,tag2" disabled={isConfigModel} />
        <div className="mt-2">
          <div className="text-xs text-gray-400 mb-1">capabilities（能力标签）</div>
          <div className="flex flex-wrap gap-2">
            {CAPABILITY_OPTIONS.map((cap) => (
              <label
                key={cap}
                className={`flex items-center gap-1 px-2 py-1 rounded text-xs cursor-pointer ${
                  capabilities.includes(cap)
                    ? 'bg-blue-500/15 text-blue-300 border border-blue-500/25'
                    : 'bg-dark-hover text-gray-400 border border-dark-border'
                }`}
              >
                <input
                  type="checkbox"
                  className="w-3 h-3"
                  checked={capabilities.includes(cap)}
                  onChange={(e) =>
                    setCapabilities(
                      e.target.checked ? [...capabilities, cap] : capabilities.filter((c) => c !== cap)
                    )
                  }
                  disabled={isConfigModel}
                />
                {cap}
              </label>
            ))}
          </div>
        </div>

        <div className="border-t border-dark-border pt-4">
          <div className="text-sm font-semibold text-gray-200 mb-3">连接配置</div>
          <Input label="baseUrl" value={baseUrl} onChange={(e: any) => setBaseUrl(e.target.value)} placeholder="https://api.openai.com/v1" disabled={isConfigModel} />
          <div className="flex items-center gap-2 mt-2">
            <Button type="button" variant="secondary" onClick={handleTestConnectivity} loading={testLoading}>测试 baseUrl</Button>
            {testResult && (
              <div className={`text-sm ${testResult.success ? 'text-green-400' : 'text-red-400'}`}>{testResult.message}</div>
            )}
          </div>

          {selectedProviderInfo?.requires_api_key && (
            <>
              <Input
                label="API Key（填写后自动创建 Adapter 并绑定）"
                name="api_key"
                autoComplete="current-password"
                value={apiKey}
                onChange={(e: any) => setApiKey(e.target.value)}
                placeholder="sk-..."
                type="password"
              />
              <div className="text-xs ml-1 -mt-1">
                {apiKey.trim() ? (
                  <span className="text-green-400">✅ 保存时将自动创建 Adapter</span>
                ) : (
                  <span className="text-gray-500">💡 API Key 将安全存储在 Adapter 中</span>
                )}
              </div>
            </>
          )}

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Input label="temperature" type="number" value={temperature} onChange={(e: any) => setTemperature(e.target.value)} disabled={isConfigModel} />
            <Input label="maxTokens" type="number" value={maxTokens} onChange={(e: any) => setMaxTokens(e.target.value)} disabled={isConfigModel} />
            <Input label="topP" type="number" value={topP} onChange={(e: any) => setTopP(e.target.value)} disabled={isConfigModel} />
          </div>
        </div>
        <button type="submit" className="hidden" tabIndex={-1} aria-hidden="true" />
      </form>
    </Modal>
  );
};

export default AddModelModal;
