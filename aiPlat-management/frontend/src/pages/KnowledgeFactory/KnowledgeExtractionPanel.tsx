/**
 * 知识工厂①：文档/粘贴文本 → 抽取 → 待确认（可入队提案）。
 * 从 KnowledgeFactoryPage 抽出，供 FDE 新建域插段内嵌灌规格复用。
 */
import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Card, CardContent, CardHeader, Button, toast } from '../../components/ui';
import { Upload, FileText, XCircle, Brain } from 'lucide-react';

const API = (path: string) => `/api/platform/apps/fde${path}`;
const DEFAULT_DOMAIN = 'lock-service';

// ═══════════════════════════════════════════════════════════
// ① KnowledgeExtractionPanel — 文件上传 + 文本粘贴双模式
// ═══════════════════════════════════════════════════════════
export const KnowledgeExtractionPanel: React.FC<{
  readonly domainId: string;
  readonly initialText?: string;
  readonly initialHint?: string;
}> = ({ domainId, initialText = '', initialHint = '' }) => {
  const [text, setText] = useState(initialText);
  const [files, setFiles] = useState<File[]>([]);
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState('');
  const [results, setResults] = useState<any[]>([]);
  const [pending, setPending] = useState<any[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (initialText.trim()) setText(initialText);
  }, [initialText]);

  const reloadPending = useCallback(() => {
    const q = domainId ? `?domain_id=${encodeURIComponent(domainId)}` : '';
    fetch(API(`/extractions/pending${q}`))
      .then((r) => r.json())
      .then((d) => setPending(d.pending || []))
      .catch(() => {});
  }, [domainId]);

  useEffect(() => {
    reloadPending();
  }, [reloadPending]);

  const mergePending = (incoming: any[]) => {
    const newPending = incoming.filter((e: any) => e.status === 'pending');
    if (!newPending.length) return;
    setPending((prev) => [
      ...newPending,
      ...prev.filter((p) => !newPending.find((n: any) => n.extraction_id === p.extraction_id)),
    ]);
  };

  const extractOne = async (payload: {
    file?: File;
    text?: string;
    docName: string;
  }) => {
    const formData = new FormData();
    if (payload.file) formData.append('file', payload.file);
    if (payload.text?.trim()) formData.append('text', payload.text);
    formData.append('domain_id', domainId || DEFAULT_DOMAIN);
    formData.append('doc_name', payload.docName);
    const r = await fetch(API('/extract'), { method: 'POST', body: formData });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || `抽取失败：${payload.docName}`);
    return d as { extractions?: any[]; warning?: string; ok?: boolean };
  };

  const handleExtract = async () => {
    if (!text.trim() && files.length === 0) return;
    setLoading(true);
    setProgress('');
    const all: any[] = [];
    let failed = 0;
    let warnings: string[] = [];
    try {
      const jobs: { label: string; run: () => Promise<{ extractions?: any[]; warning?: string; ok?: boolean }> }[] = [];
      files.forEach((f) => {
        jobs.push({
          label: f.name,
          run: () => extractOne({ file: f, docName: f.name }),
        });
      });
      if (text.trim()) {
        jobs.push({
          label: '粘贴文本',
          run: () =>
            extractOne({
              text,
              docName: `粘贴文本-${new Date().toISOString().slice(0, 10)}`,
            }),
        });
      }

      for (let i = 0; i < jobs.length; i++) {
        const job = jobs[i];
        setProgress(`正在抽取 ${i + 1}/${jobs.length}：${job.label}`);
        try {
          const d = await job.run();
          const batch = d.extractions || [];
          all.push(...batch);
          mergePending(batch);
          if (d.warning) warnings.push(`${job.label}：${d.warning}`);
        } catch {
          failed += 1;
        }
      }

      setResults(all);
      if (files.length) setFiles([]);
      if (text.trim()) setText('');
      if (fileInputRef.current) fileInputRef.current.value = '';
      // 以服务端为准刷新待确认（含 domain 过滤），避免只依赖本批 merge
      reloadPending();

      const entityTotal = all.reduce((s, r) => s + (r.entity_count || 0), 0);
      const pendingCount = all.filter((r) => r.status === 'pending').length;

      if (entityTotal > 0 && failed === 0) {
        toast?.success?.(
          `完成：${jobs.length} 份 · ${entityTotal} 实体` +
            (pendingCount ? ` · ${pendingCount} 条待确认` : ''),
        );
      } else if (entityTotal > 0 && failed > 0) {
        toast?.info?.(`部分完成：${entityTotal} 实体，失败 ${failed} 份`);
      } else if (warnings.length) {
        toast?.error?.(warnings[0]);
      } else if (failed > 0) {
        toast?.error?.('抽取请求失败，请检查平台服务与模型是否可用');
      } else {
        toast?.error?.(
          '抽取结果为空（0 实体）。常见原因：LLM 不可用，或 PDF 无法抽出文字。请改用粘贴纯文本重试。',
        );
      }
    } catch {
      toast?.error?.('抽取失败');
    } finally {
      setLoading(false);
      setProgress('');
    }
  };

  const handleConfirm = async (id: string) => {
    try {
      const r = await fetch(API(`/extractions/${id}/confirm`), { method: 'POST' });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '确认失败');
      setPending(prev => prev.filter(p => p.extraction_id !== id));
      toast?.success?.(
        `已确认：信号 ${d.signal_id || '—'}` +
          (d.proposal_id ? ` · 提案 ${d.proposal_id}（见③）` : '') +
          (d.graph_write && !d.graph_write.error
            ? ` · 知识图 +${(d.graph_write.created_entities || []).length} 实体 / ${(d.graph_write.relations || []).length} 关系`
            : ' · 说明书 YAML 未改') +
          `；活本体未改`,
      );
      if (d.proposal_id && typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('factory-proposal-enqueued', { detail: d.proposal_id }));
      }
    } catch (e: any) {
      toast?.error?.(e?.message || '确认失败');
    }
  };

  const handleReject = async (id: string) => {
    await fetch(API(`/extractions/${id}/reject`), { method: 'POST' });
    setPending(prev => prev.filter(p => p.extraction_id !== id));
    toast?.info?.('已忽略');
  };

  const addFiles = (list: FileList | File[] | null) => {
    if (!list || !list.length) return;
    const next = Array.from(list);
    setFiles((prev) => {
      const names = new Set(prev.map((f) => `${f.name}:${f.size}`));
      const merged = [...prev];
      for (const f of next) {
        const key = `${f.name}:${f.size}`;
        if (!names.has(key)) {
          names.add(key);
          merged.push(f);
        }
      }
      return merged;
    });
    setText('');
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    addFiles(e.target.files);
    e.target.value = '';
  };

  const removeFileAt = (idx: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== idx));
  };

  const clearFiles = () => {
    setFiles([]);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  return (
    <Card id="factory-extract" className="border-blue-500/20">
      <CardHeader>
        <div className="flex items-center gap-2">
          <div className="p-1.5 rounded bg-blue-500/10 text-blue-400">
            <Brain className="w-5 h-5" />
          </div>
          <div>
            <span className="text-sm font-semibold text-gray-100">① 上传或粘贴文档</span>
            <span className="text-[11px] text-gray-500 ml-2">分析 → 确认 = 写入知识图（实体/关系）</span>
          </div>
          {pending.length > 0 && (
            <span className="text-[10px] bg-yellow-500/20 text-yellow-400 px-2 py-0.5 rounded ml-auto">
              {pending.length} 条待你确认
            </span>
          )}
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        {/* File upload area */}
        <div
          className={`border-2 border-dashed rounded-lg p-4 text-center cursor-pointer transition-colors ${
            files.length ? 'border-blue-500 bg-blue-500/5' : 'border-gray-700 hover:border-gray-500'
          }`}
          onClick={() => fileInputRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); }}
          onDrop={(e) => {
            e.preventDefault();
            e.stopPropagation();
            addFiles(e.dataTransfer.files);
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.docx,.doc,.txt,.md,.pptx,.xlsx,.csv,.html,.json,.xml"
            onChange={handleFileChange}
            className="hidden"
          />
          {files.length > 0 ? (
            <div className="space-y-2 text-left" onClick={(e) => e.stopPropagation()}>
              <div className="flex items-center justify-between text-[11px] text-gray-400 px-0.5">
                <span>已选 {files.length} 个文件（可继续添加）</span>
                <button type="button" className="text-red-400/80 hover:text-red-300" onClick={clearFiles}>
                  清空
                </button>
              </div>
              <ul className="max-h-36 overflow-auto space-y-1">
                {files.map((f, i) => (
                  <li
                    key={`${f.name}-${f.size}-${i}`}
                    className="flex items-center gap-2 rounded bg-gray-900/60 px-2 py-1.5"
                  >
                    <FileText className="w-3.5 h-3.5 text-blue-400 shrink-0" />
                    <span className="text-xs text-blue-200 truncate flex-1">{f.name}</span>
                    <span className="text-[10px] text-gray-500 shrink-0">{(f.size / 1024).toFixed(1)} KB</span>
                    <button
                      type="button"
                      className="text-gray-500 hover:text-red-400"
                      onClick={() => removeFileAt(i)}
                      title="移除"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
              <div className="text-[10px] text-gray-500 text-center pt-1">
                点击空白处或拖拽可继续添加文件
              </div>
            </div>
          ) : (
            <div className="text-gray-500">
              <Upload className="w-5 h-5 mx-auto mb-1" />
              <span className="text-xs">拖拽多个文件至此，或点击多选上传 (PDF/Word/Markdown/Excel 等)</span>
            </div>
          )}
        </div>

        {/* Text paste area */}
        <div className="relative">
          <div className="text-[10px] text-gray-500 mb-1">
            或直接粘贴一段说明文字
          </div>
          {initialHint ? (
            <div className="mb-1.5 text-[11px] text-amber-100/90 rounded border border-amber-800/40 bg-amber-950/25 px-2 py-1.5 leading-relaxed">
              {initialHint}
            </div>
          ) : null}
          <textarea
            className="w-full h-28 bg-gray-800 border border-gray-700 rounded p-2.5 text-xs text-gray-200 resize-y"
            placeholder="例如：产品手册、安装流程、告警说明…"
            value={text}
            onChange={e => setText(e.target.value)}
          />
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <Button
            variant="default"
            size="sm"
            loading={loading}
            onClick={handleExtract}
            disabled={!text.trim() && files.length === 0}
          >
            {files.length > 0
              ? `开始分析（${files.length} 个文件${text.trim() ? ' + 文字' : ''}）`
              : '开始分析'}
          </Button>
          {progress && <span className="text-[11px] text-sky-400">{progress}</span>}
          {results.length > 0 && !loading && (
            <span className="text-xs text-gray-400">
              最近找出{' '}
              <span className={results.some((r) => r.entity_count > 0) ? 'text-green-400' : 'text-amber-400'}>
                {results.reduce((s: number, r: any) => s + (r.entity_count || 0), 0)} 项
              </span>
            </span>
          )}
        </div>

        {results.length > 0 && !loading && results.every((r) => !(r.entity_count > 0)) && (
          <div className="rounded border border-amber-800/40 bg-amber-950/20 px-3 py-2 text-[11px] text-amber-100/90 leading-relaxed">
            这次没有找出可用内容，下方不会出现待确认列表。
            请确认模型可用，或改成粘贴纯文本再试。扫描版 PDF 往往读不出字。
          </div>
        )}

        {/* Pending confirmations */}
        {pending.length > 0 && (
          <div className="space-y-2 pt-2 border-t border-gray-700/50">
            <div className="text-xs text-gray-500">
              待你确认（{pending.length}）
              <span className="text-[10px] text-gray-600 ml-1">— 点确认后才会进入「写入说明书」</span>
            </div>
            {pending.map((p: any) => {
              let preview: { name?: string; class_type?: string }[] = [];
              try {
                const raw = typeof p.entities_json === 'string' ? JSON.parse(p.entities_json) : p.entities_json;
                if (Array.isArray(raw)) preview = raw.slice(0, 6);
              } catch {
                preview = [];
              }
              if (!preview.length && Array.isArray(p.top_entities)) preview = p.top_entities.slice(0, 6);
              return (
                <div key={p.extraction_id} className="p-2.5 rounded bg-gray-800/50 border border-yellow-700/30">
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <span className="text-xs text-gray-200">{p.source_doc}</span>
                      <span className="text-[10px] text-gray-500 ml-2">
                        {((p.overall_confidence || 0) * 100).toFixed(0)}% · {p.entity_count}实体 · {p.relation_count}关系
                      </span>
                      {preview.length > 0 && (
                        <div className="mt-1 flex flex-wrap gap-1">
                          {preview.map((e, i) => (
                            <span
                              key={`${e.name || i}-${i}`}
                              className="text-[10px] px-1.5 py-0.5 rounded bg-gray-900/80 text-amber-100/90 border border-amber-900/40"
                            >
                              {e.name || '?'}
                              {e.class_type ? (
                                <span className="text-gray-500 ml-1">{e.class_type}</span>
                              ) : null}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                    <div className="flex gap-1 shrink-0">
                      <Button
                        variant="ghost"
                        size="sm"
                        className="text-green-400 text-[10px] py-0 h-6"
                        onClick={() => handleConfirm(p.extraction_id)}
                      >
                        确认
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        className="text-red-400 text-[10px] py-0 h-6"
                        onClick={() => handleReject(p.extraction_id)}
                      >
                        忽略
                      </Button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </CardContent>
    </Card>
  );
};

export default KnowledgeExtractionPanel;
