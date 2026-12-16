/**
 * 小朱专用 Agent 页 — platform_consultant 工作台。
 * 与浮层共用 useVoiceChat / 同一答问契约；本页承载完整对话与本页上下文。
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Loader2, Send, ExternalLink } from 'lucide-react';
import { useVoiceChat } from '../../../hooks/useVoiceChat';
import {
  consultantPageBundle,
  subscribePageData,
} from '../../../lib/pageDataBridge';
import { getPageInfo } from '../../../pageManifest';
import { getUiRole } from '../../../lib/roleMenuAccess';
import AnswerAuditBadge from '../../../components/digital-human/AnswerAuditBadge';

const XIAOZHU_ROUTE = '/workspace/xiaozhu';

export default function XiaozhuPage() {
  const location = useLocation();
  const {
    status,
    messages,
    error,
    modelName,
    sendText,
    sendContext,
  } = useVoiceChat({ textOnly: true });
  const [draft, setDraft] = useState('');
  const [contextSnap, setContextSnap] = useState('');
  const [focusRoute, setFocusRoute] = useState('/knowledge/business');

  useEffect(() => {
    try {
      const q = new URLSearchParams(location.search).get('from');
      if (q && q.startsWith('/')) setFocusRoute(q);
    } catch {
      /* ignore */
    }
  }, [location.search]);

  const refreshContext = useCallback(
    (question = '') => {
      try {
        const route = focusRoute || XIAOZHU_ROUTE;
        const meta = getPageInfo(route);
        const bundle = consultantPageBundle(route, 2000, question);
        setContextSnap(bundle.pageData.slice(0, 4000));
        void sendContext({
          route,
          label: meta?.label || route,
          purpose: meta?.purpose,
          data: bundle.pageData,
          dom: bundle.dom,
          ui_role: getUiRole(),
        });
      } catch {
        /* ignore */
      }
    },
    [focusRoute, sendContext],
  );

  useEffect(() => {
    refreshContext();
    return subscribePageData(() => refreshContext());
  }, [refreshContext]);

  const onSend = () => {
    const t = draft.trim();
    if (!t || status === 'thinking') return;
    setDraft('');
    // 为什么：跟进问「这个功能」缺指代；拼近轮问句供指代消解
    const prior = messages
      .slice(-4)
      .map((m) => String(m.text || '').trim())
      .filter(Boolean)
      .join(' ');
    refreshContext(prior ? `${prior}\n${t}` : t);
    void sendText(t);
  };

  return (
    <div className="flex flex-col h-[calc(100vh-4rem)] max-w-6xl mx-auto p-4 gap-4 text-gray-100">
      <header className="flex items-start justify-between gap-3 shrink-0">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">小朱</h1>
          <p className="text-sm text-gray-400 mt-1">
            平台咨询顾问（platform_consultant）：理解所问 → Skill 取证 → 核对后作答。指导≠代执行。
          </p>
          {modelName ? (
            <p className="text-xs text-gray-500 mt-1">模型：{modelName}</p>
          ) : null}
        </div>
        <Link
          to="/workspace/agents"
          className="text-xs text-primary flex items-center gap-1 hover:underline shrink-0"
        >
          应用库 Agent <ExternalLink className="w-3 h-3" />
        </Link>
      </header>

      <div className="flex flex-1 min-h-0 gap-4 flex-col md:flex-row">
        <section className="flex-1 flex flex-col min-h-0 rounded-lg border border-dark-border bg-dark-card">
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {messages.length === 0 ? (
              <p className="text-sm text-gray-500">
                在此询问当前页怎么用、域必填字段、下一步怎么走。字段题由 Agent 调
                query_platform_knowledge 取证，不再硬念答法包。
              </p>
            ) : null}
            {messages.map((m, i) => {
              const isLastAssistant = m.role === 'assistant' && i === messages.length - 1;
              return (
              <div
                key={`${m.role}-${i}`}
                className={
                  m.role === 'user'
                    ? 'text-sm ml-8 text-right'
                    : 'text-sm mr-8 text-left text-gray-200'
                }
              >
                <span
                  className={
                    m.role === 'user'
                      ? 'inline-block px-3 py-2 rounded-lg bg-primary/20'
                      : 'inline-block px-3 py-2 rounded-lg bg-dark-bg border border-dark-border'
                  }
                >
                  {m.text}
                  {m.role === 'assistant' && (m.audit || m.citations?.length) ? (
                    <AnswerAuditBadge audit={m.audit} citations={m.citations} />
                  ) : null}
                </span>
                {isLastAssistant && status === 'idle' && m.clarifyOptions?.length ? (
                  <div className="mt-1 flex flex-wrap gap-1 justify-start">
                    {m.clarifyOptions.map((opt) => (
                      <button
                        key={opt}
                        type="button"
                        className="text-xs px-2 py-1 rounded border border-dark-border bg-dark-bg hover:border-primary"
                        onClick={() => { void sendText(opt); }}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                ) : null}
              </div>
              );
            })}
            {status === 'thinking' ? (
              <div className="flex items-center gap-2 text-sm text-gray-400">
                <Loader2 className="w-4 h-4 animate-spin" /> 思考中…
              </div>
            ) : null}
            {error ? <p className="text-sm text-red-400">{error}</p> : null}
          </div>
          <div className="p-3 border-t border-dark-border flex gap-2">
            <input
              className="flex-1 bg-dark-bg border border-dark-border rounded px-3 py-2 text-sm outline-none focus:border-primary"
              placeholder="问小朱…"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  onSend();
                }
              }}
              data-testid="xiaozhu-input"
            />
            <button
              type="button"
              onClick={onSend}
              disabled={status === 'thinking' || !draft.trim()}
              className="px-3 py-2 rounded bg-primary text-white text-sm disabled:opacity-40 flex items-center gap-1"
            >
              <Send className="w-4 h-4" /> 发送
            </button>
          </div>
        </section>

        <aside className="md:w-80 shrink-0 flex flex-col min-h-0 rounded-lg border border-dark-border bg-dark-card p-3">
          <h2 className="text-sm font-medium mb-2">关注页上下文</h2>
          <p className="text-xs text-gray-500 mb-2">
            来自 <code className="text-gray-400">{focusRoute}</code> 的 pageData
            摘要；完整取证由 Agent Skill 完成。
          </p>
          <pre className="flex-1 overflow-auto text-xs text-gray-400 whitespace-pre-wrap break-words">
            {contextSnap || '（暂无上报；打开业务说明书等页后用 ?from=/path 回到本页）'}
          </pre>
        </aside>
      </div>
    </div>
  );
}
