import React, { useRef, useState, useEffect, useCallback } from 'react';
import { Minimize2, ChevronUp, ChevronDown, Loader2, Send } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useVoiceChat, ChatStatus } from '../../hooks/useVoiceChat';
import { getPageInfo } from '../../pageManifest';
import { consultantPageBundle, subscribePageData } from '../../lib/pageDataBridge';
import { getUiRole, isRouteVisibleForRole } from '../../lib/roleMenuAccess';
import AnimatedAvatar from './AnimatedAvatar';
import AnswerAuditBadge from './AnswerAuditBadge';

const POS_STORAGE_KEY = 'aiplat.digital_human.pos';
const ICON_SIZE = 56;
const PANEL_WIDTH = 320;
const PANEL_COLLAPSED_WIDTH = 112; // avatar + minimize/collapse; keep a real drag strip
const PANEL_HEIGHT_APPROX = 420;
const DRAG_THRESHOLD_PX = 5;

function clampPos(x: number, y: number, w: number, h: number) {
  const maxX = Math.max(8, window.innerWidth - w - 8);
  const maxY = Math.max(8, window.innerHeight - h - 8);
  return {
    x: Math.min(Math.max(8, x), maxX),
    y: Math.min(Math.max(8, y), maxY),
  };
}

function loadSavedPos(): { x: number; y: number } | null {
  try {
    const raw = localStorage.getItem(POS_STORAGE_KEY);
    if (!raw) return null;
    const p = JSON.parse(raw);
    if (typeof p?.x === 'number' && typeof p?.y === 'number') return { x: p.x, y: p.y };
  } catch {
    /* ignore */
  }
  return null;
}

function savePos(p: { x: number; y: number }) {
  try {
    localStorage.setItem(POS_STORAGE_KEY, JSON.stringify(p));
  } catch {
    /* ignore */
  }
}

/** 已在目标路由（或子路径）时不再出示「打开/去某某页」CTA。 */
export function isAlreadyOnRoute(current: string | undefined, target: string): boolean {
  if (!current || !target.startsWith('/')) return false;
  const c = current.replace(/\/+$/, '') || '/';
  const t = target.replace(/\/+$/, '') || '/';
  return c === t || c.startsWith(`${t}/`);
}

export default function FloatingDigitalHuman({ currentRoute }: { currentRoute?: string }) {
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [minimized, setMinimized] = useState(true);
  const [position, setPosition] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const dragRef = useRef({
    startX: 0,
    startY: 0,
    posX: 0,
    posY: 0,
    moved: false,
    pointerId: -1,
  });
  const suppressClickRef = useRef(false);

  const {
    status,
    messages,
    error,
    answer,
    modelName,
    modelPurpose,
    evolutionPending,
    evolutionProposals,
    sendText,
    sendContext,
    sendFeedback,
    refreshEvolutionProposals,
    decideEvolutionProposal,
    scanDomainEvolution,
    audioRef,
  } = useVoiceChat({
    textOnly: true,
  });
  const [ratedLast, setRatedLast] = useState<'good' | 'bad' | ''>('');
  const [draft, setDraft] = useState('');
  const [handoffCard, setHandoffCard] = useState<
    { route: string; label: string; denied?: boolean } | null
  >(null);

  useEffect(() => {
    if (!minimized) {
      void refreshEvolutionProposals();
    }
  }, [minimized, refreshEvolutionProposals]);

  useEffect(() => {
    setRatedLast('');
  }, [answer]);

  /** 刷新可见快照 + pageData；提问时带问句，按问句裁名词解释。 */
  const pushLiveContext = useCallback(
    (question = '') => {
      if (!currentRoute) return;
      const meta = getPageInfo(currentRoute);
      const bundle = consultantPageBundle(currentRoute, 2000, question);
      const uiRole = getUiRole();
      if (meta) {
        sendContext({
          route: currentRoute,
          label: meta.label,
          group: meta.group,
          groupLabel: meta.groupLabel,
          purpose: meta.purpose,
          data: bundle.pageData,
          dom: bundle.dom,
          ui_role: uiRole,
        });
      } else {
        sendContext({
          route: currentRoute,
          data: bundle.pageData,
          dom: bundle.dom,
          ui_role: uiRole,
        });
      }
    },
    [currentRoute, sendContext],
  );

  useEffect(() => {
    pushLiveContext();
    return subscribePageData(() => pushLiveContext());
  }, [pushLiveContext]);

  const askText = useCallback(
    (raw: string) => {
      const text = (raw || '').trim();
      if (!text) return;
      // 为什么：跟进问「这个功能…」缺指代；拼近轮问句供指代消解
      const prior = messages
        .slice(-4)
        .map((m) => String(m.text || '').trim())
        .filter(Boolean)
        .join(' ');
      pushLiveContext(prior ? `${prior}\n${text}` : text);
      void sendText(text);
      setDraft('');
    },
    [messages, pushLiveContext, sendText],
  );

  const submitDraft = useCallback(() => {
    if (status === 'thinking') return;
    askText(draft);
  }, [askText, draft, status]);

  useEffect(() => {
    if (!answer) {
      setHandoffCard(null);
      return;
    }
    // Never auto-navigate: both handoff and navigate become a clickable CTA.
    // (Auto [ACTION:navigate:/diagnostics/runs] yanked users off Eval Center.)
    const handoff = answer.match(/\[ACTION:handoff:([^\]]+)\]/);
    const nav = answer.match(/\[ACTION:navigate:([^\]]+)\]/);
    const route = String(handoff?.[1] || nav?.[1] || '').trim();
    if (route.startsWith('/')) {
      // 已在本页还推销「打开 FDE」等 → 噪音；同路由不展示 CTA。
      if (isAlreadyOnRoute(currentRoute, route)) {
        setHandoffCard(null);
        return;
      }
      // Hard gate: do not offer navigate CTA for routes outside role menu.
      if (!isRouteVisibleForRole(route)) {
        setHandoffCard({
          route,
          label: '当前身份无权访问该页面',
          denied: true,
        });
        return;
      }
      const pageLabel = getPageInfo(route)?.label || '';
      const label = handoff
        ? route.startsWith('/governance')
          ? '去治理里确认审批'
          : route.startsWith('/core/runs') || route.startsWith('/diagnostics/runs')
            ? '去运行记录查看'
            : pageLabel
              ? `去「${pageLabel}」继续`
              : '去对应页面继续'
        : pageLabel
          ? `打开「${pageLabel}」`
          : route.startsWith('/diagnostics/fde')
            ? '打开 FDE 工作台'
            : route.startsWith('/diagnostics/runs')
              ? '打开运行记录'
              : '打开对应页面';
      setHandoffCard({ route, label });
      return;
    }
    setHandoffCard(null);
  }, [answer, currentRoute]);

  /** Hide machine ACTION markers; strip trailing 溯源 when badge already shows provenance. */
  const displayText = (text: string, stripProvenance = false) => {
    let t = (text || '').replace(/\s*\[ACTION:\w+:[^\]]+\]\s*/g, '\n').trim();
    if (stripProvenance) {
      // 为什么：旧答可能仍含脚注「溯源：」；与 AnswerAuditBadge 并排会双行
      t = t.replace(/(?:\n|^)溯源：[^\n]*(?:\n溯源：[^\n]*)*$/g, '').trim();
    }
    return t;
  };

  useEffect(() => {
    const saved = loadSavedPos();
    if (saved) {
      setPosition(clampPos(saved.x, saved.y, ICON_SIZE, ICON_SIZE + 28));
      return;
    }
    setPosition(
      clampPos(
        window.innerWidth - ICON_SIZE - 20,
        window.innerHeight - ICON_SIZE - 20,
        ICON_SIZE,
        ICON_SIZE,
      ),
    );
  }, []);

  useEffect(() => {
    const onResize = () => {
      setPosition((p) =>
        clampPos(
          p.x,
          p.y,
          minimized ? ICON_SIZE : collapsed ? PANEL_COLLAPSED_WIDTH : PANEL_WIDTH,
          minimized ? ICON_SIZE : PANEL_HEIGHT_APPROX,
        ),
      );
    };
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, [minimized, collapsed]);

  const boxSize = minimized
    ? { w: ICON_SIZE, h: ICON_SIZE }
    : {
        w: collapsed ? PANEL_COLLAPSED_WIDTH : PANEL_WIDTH,
        h: collapsed ? 40 : PANEL_HEIGHT_APPROX,
      };

  const onPointerDown = useCallback(
    (e: React.PointerEvent) => {
      if (e.button !== 0 && e.pointerType === 'mouse') return;
      // Header is the drag handle; buttons/inputs inside must not start capture
      // or Minimize / collapse clicks never fire (pointer captured by parent).
      const t = e.target as HTMLElement | null;
      if (t?.closest?.('button, input, textarea, a, [data-no-drag]')) return;
      e.currentTarget.setPointerCapture?.(e.pointerId);
      setDragging(true);
      dragRef.current = {
        startX: e.clientX,
        startY: e.clientY,
        posX: position.x,
        posY: position.y,
        moved: false,
        pointerId: e.pointerId,
      };
      suppressClickRef.current = false;
    },
    [position.x, position.y],
  );

  useEffect(() => {
    if (!dragging) return;
    const onMove = (e: PointerEvent) => {
      const dx = e.clientX - dragRef.current.startX;
      const dy = e.clientY - dragRef.current.startY;
      if (!dragRef.current.moved && Math.hypot(dx, dy) >= DRAG_THRESHOLD_PX) {
        dragRef.current.moved = true;
        suppressClickRef.current = true;
      }
      if (!dragRef.current.moved) return;
      setPosition(
        clampPos(dragRef.current.posX + dx, dragRef.current.posY + dy, boxSize.w, boxSize.h),
      );
    };
    const onUp = () => {
      setDragging(false);
      setPosition((p) => {
        const next = clampPos(p.x, p.y, boxSize.w, boxSize.h);
        savePos(next);
        return next;
      });
    };
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    return () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
    };
  }, [dragging, boxSize.w, boxSize.h]);

  const isActive = status === 'thinking';
  const statusText: Record<ChatStatus, string> = {
    idle: '文字咨询',
    wake: '连接中...',
    listening: '输入中...',
    thinking: '思考中...',
    speaking: '回答中...',
  };

  if (minimized) {
    const handleActivate = () => {
      if (suppressClickRef.current) {
        suppressClickRef.current = false;
        return;
      }
      setMinimized(false);
    };

    return (
      <div
        style={{
          position: 'fixed',
          left: position.x,
          top: position.y,
          zIndex: 9999,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 6,
          touchAction: 'none',
        }}
      >
        <div
          style={{
            position: 'absolute',
            bottom: '100%',
            marginBottom: 6,
            background: 'rgba(22,27,34,0.9)',
            color: '#9CA3AF',
            padding: '4px 10px',
            borderRadius: 8,
            fontSize: 11,
            whiteSpace: 'nowrap',
            pointerEvents: 'none',
          }}
        >
          拖动可移动 · 点击打开小朱（文字咨询）
        </div>
        <div
          onPointerDown={onPointerDown}
          onClick={handleActivate}
          title="拖动移动位置；点击打开文字咨询"
          style={{
            width: ICON_SIZE,
            height: ICON_SIZE,
            borderRadius: '50%',
            border: '2px solid rgba(59,130,246,0.4)',
            boxShadow: '0 4px 24px rgba(59,130,246,0.2)',
            cursor: dragging ? 'grabbing' : 'grab',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            overflow: 'hidden',
            position: 'relative',
            transition: dragging ? 'none' : 'transform 0.2s, box-shadow 0.2s',
            userSelect: 'none',
          }}
          onMouseEnter={(e) => {
            if (!dragging) e.currentTarget.style.transform = 'scale(1.08)';
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.transform = 'scale(1.0)';
          }}
        >
          <img
            src="/avatar-lorelei.svg"
            alt="小朱"
            draggable={false}
            style={{ width: 52, height: 52, borderRadius: '50%', objectFit: 'cover', pointerEvents: 'none' }}
          />
        </div>
      </div>
    );
  }

  return (
    <div
      style={{
        position: 'fixed',
        zIndex: 9999,
        left: position.x,
        top: position.y,
        width: collapsed ? PANEL_COLLAPSED_WIDTH : PANEL_WIDTH,
        transition: collapsed && !dragging ? 'width 0.3s' : 'none',
        background: 'rgba(22,27,34,0.95)',
        backdropFilter: 'blur(12px)',
        border: `1px solid ${isActive ? 'rgba(59,130,246,0.5)' : 'rgba(48,54,61,0.8)'}`,
        borderRadius: 16,
        boxShadow: isActive
          ? '0 8px 40px rgba(59,130,246,0.25)'
          : '0 4px 20px rgba(0,0,0,0.3)',
        overflow: 'hidden',
      }}
    >
      <div
        style={{
          height: 40,
          padding: '0 8px 0 12px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 4,
          background: 'rgba(59,130,246,0.08)',
          borderBottom: '1px solid rgba(48,54,61,0.5)',
          userSelect: 'none',
        }}
      >
        {/* Drag only on the left strip — not the whole header — so buttons stay clickable. */}
        <div
          onPointerDown={onPointerDown}
          title="拖动移动位置"
          style={{
            flex: 1,
            minWidth: 28,
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            cursor: dragging ? 'grabbing' : 'grab',
            touchAction: 'none',
            height: '100%',
          }}
        >
          <img
            src="/avatar-lorelei.svg"
            alt="小朱"
            draggable={false}
            style={{
              width: 24,
              height: 24,
              borderRadius: '50%',
              objectFit: 'cover',
              pointerEvents: 'none',
              flexShrink: 0,
            }}
          />
          {!collapsed && (
            <span style={{ fontSize: 13, fontWeight: 600, color: '#E5E7EB' }}>小朱</span>
          )}
          {!collapsed && (
            <span
              style={{
                fontSize: 10,
                color: '#60A5FA',
                background: 'rgba(59,130,246,0.15)',
                borderRadius: 4,
                padding: '1px 6px',
                flexShrink: 0,
              }}
            >
              {statusText[status]}
            </span>
          )}
          {!collapsed && modelName && (
            <span
              title={modelPurpose ? `${modelName} · ${modelPurpose}` : modelName}
              style={{
                fontSize: 10,
                color: '#9CA3AF',
                maxWidth: 168,
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
            >
              {modelPurpose ? `${modelName} · ${modelPurpose}` : modelName}
            </span>
          )}
        </div>
        <div style={{ display: 'flex', gap: 2, flexShrink: 0 }}>
          {!collapsed && !isAlreadyOnRoute(currentRoute, '/workspace/xiaozhu') && (
            <button
              type="button"
              data-no-drag
              onClick={() => {
                const from =
                  currentRoute && currentRoute !== '/workspace/xiaozhu'
                    ? `?from=${encodeURIComponent(currentRoute)}`
                    : '';
                navigate(`/workspace/xiaozhu${from}`);
                setMinimized(true);
              }}
              style={{
                background: 'none',
                border: 'none',
                color: '#60A5FA',
                cursor: 'pointer',
                padding: '4px 6px',
                fontSize: 11,
              }}
              title="打开小朱工作台"
            >
              工作台
            </button>
          )}
          <button
            type="button"
            onClick={() => setMinimized(true)}
            style={{ background: 'none', border: 'none', color: '#9CA3AF', cursor: 'pointer', padding: 4 }}
            title="最小化"
            aria-label="最小化"
          >
            <Minimize2 size={14} />
          </button>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            style={{ background: 'none', border: 'none', color: '#9CA3AF', cursor: 'pointer', padding: 4 }}
            title={collapsed ? '展开' : '折叠'}
            aria-label={collapsed ? '展开' : '折叠'}
          >
            {collapsed ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          </button>
        </div>
      </div>

      {!collapsed && (
        <div style={{ display: 'flex', justifyContent: 'center', padding: '12px 0 4px' }}>
          <AnimatedAvatar state={status === 'thinking' ? 'thinking' : 'idle'} audioAmplitude={0} size={96} />
        </div>
      )}

      {!collapsed && (
        <>
          {(messages.length > 0 || answer) && (
            <div style={{ margin: '8px 12px 0', maxHeight: 220, overflowY: 'auto' }}>
              {(messages.length > 0 ? messages.slice(-8) : [{ role: 'assistant' as const, text: answer }]).map((m, i, arr) => {
                const isLastAssistant = m.role === 'assistant' && i === arr.length - 1;
                return (
                  <div
                    key={i}
                    style={{
                      padding: '6px 10px',
                      marginBottom: 4,
                      borderRadius: 8,
                      fontSize: 12,
                      lineHeight: 1.4,
                      background: m.role === 'user' ? 'rgba(59,130,246,0.1)' : 'rgba(59,130,246,0.08)',
                      border: m.role === 'assistant' ? '1px solid rgba(59,130,246,0.2)' : 'none',
                      color: m.role === 'user' ? '#93C5FD' : '#D1D5DB',
                      whiteSpace: 'pre-wrap',
                      userSelect: 'text',
                      WebkitUserSelect: 'text',
                      cursor: 'text',
                    }}
                  >
                    {m.role === 'user' ? '你：' : '小朱：'}
                    {m.role === 'assistant'
                      ? displayText(
                          m.text,
                          Boolean(m.audit || (m.citations && m.citations.length)),
                        )
                      : m.text}
                    {m.role === 'assistant' && (m.audit || m.citations?.length) ? (
                      <AnswerAuditBadge audit={m.audit} citations={m.citations} />
                    ) : null}
                    {isLastAssistant && status === 'idle' && m.clarifyOptions?.length ? (
                      <div style={{ marginTop: 6, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                        {m.clarifyOptions.map((opt) => (
                          <button
                            key={opt}
                            type="button"
                            onClick={() => askText(opt)}
                            style={{
                              fontSize: 11,
                              padding: '2px 8px',
                              borderRadius: 6,
                              border: '1px solid rgba(59,130,246,0.35)',
                              background: 'rgba(15,23,42,0.6)',
                              color: '#93C5FD',
                              cursor: 'pointer',
                            }}
                          >
                            {opt}
                          </button>
                        ))}
                      </div>
                    ) : null}
                    {isLastAssistant && status === 'idle' && (
                      <div style={{ marginTop: 6, display: 'flex', gap: 8, alignItems: 'center' }}>
                        <button
                          type="button"
                          disabled={!!ratedLast}
                          onClick={() => {
                            const audit = m.audit;
                            const suitable = String(audit?.curation_suitable || '').trim();
                            const st = String(audit?.status || '').trim();
                            const soft = Boolean(audit?.soft_advisory);
                            const risky =
                              suitable === 'avoid'
                              || (st === 'untrusted' && !soft);
                            if (risky) {
                              const okConfirm = window.confirm(
                                '依据审计不建议把本句当进化素材入库。\n'
                                + '仍要点「有用」强制记入策展吗？\n'
                                + (audit?.curation_hint
                                  ? `\n（${audit.curation_hint}）`
                                  : ''),
                              );
                              if (!okConfirm) return;
                            } else if (suitable === 'caution' || soft) {
                              const okConfirm = window.confirm(
                                '依据审计提示谨慎策展（部分可采信或低把握）。\n'
                                + '确认后才会记入策展样本。继续？',
                              );
                              if (!okConfirm) return;
                            }
                            void sendFeedback('good').then((ok) => {
                              if (ok) setRatedLast('good');
                            });
                          }}
                          style={{
                            fontSize: 11,
                            padding: '2px 8px',
                            borderRadius: 6,
                            border: '1px solid rgba(52,211,153,0.35)',
                            background: ratedLast === 'good' ? 'rgba(52,211,153,0.2)' : 'transparent',
                            color: '#6EE7B7',
                            cursor: ratedLast ? 'default' : 'pointer',
                          }}
                          title="答得有用，记入策展样本（审计仅旁证；不建议入库时会二次确认）"
                        >
                          有用
                        </button>
                        <button
                          type="button"
                          disabled={!!ratedLast}
                          onClick={() => {
                            void sendFeedback('bad').then((ok) => {
                              if (ok) setRatedLast('bad');
                            });
                          }}
                          style={{
                            fontSize: 11,
                            padding: '2px 8px',
                            borderRadius: 6,
                            border: '1px solid rgba(248,113,113,0.35)',
                            background: ratedLast === 'bad' ? 'rgba(248,113,113,0.2)' : 'transparent',
                            color: '#FCA5A5',
                            cursor: ratedLast ? 'default' : 'pointer',
                          }}
                          title="答得不对。请在输入框打：「不对，应该是…」收成标准答法草稿，并记一笔提醒"
                        >
                          不对
                        </button>
                        {ratedLast === 'good' && (
                          <span style={{ fontSize: 10, color: '#6B7280' }}>已记入策展+进化提案</span>
                        )}
                        {ratedLast === 'bad' && (
                          <span style={{ fontSize: 10, color: '#FCA5A5' }}>
                            请输入「不对，应该是…」收成标准答法草稿+笔记+待确认建议
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {!collapsed && (
            <div
              style={{
                margin: '0 12px 8px',
                display: 'flex',
                gap: 8,
                alignItems: 'center',
              }}
            >
              <button
                type="button"
                onClick={() => void scanDomainEvolution().then(() => refreshEvolutionProposals())}
                style={{
                  fontSize: 10,
                  padding: '3px 8px',
                  borderRadius: 4,
                  border: '1px solid rgba(96,165,250,0.45)',
                  background: 'transparent',
                  color: '#93C5FD',
                  cursor: 'pointer',
                }}
                title="扫描 FDE/评测/知识缺口，写入待批提案"
              >
                扫描领域进化
              </button>
            </div>
          )}

          {!collapsed && evolutionPending > 0 && (
            <div
              style={{
                margin: '0 12px 8px',
                padding: '8px 10px',
                borderRadius: 8,
                border: '1px solid rgba(251,191,36,0.35)',
                background: 'rgba(251,191,36,0.08)',
                fontSize: 11,
                color: '#FDE68A',
              }}
            >
              <div style={{ marginBottom: 6 }}>
                待你确认 {evolutionPending} 条（同意≠换线上模型；拿不准请拒绝）
              </div>
              {(evolutionProposals.length ? evolutionProposals : []).slice(0, 3).map((p, idx) => (
                <div
                  key={p.id}
                  style={{
                    marginBottom: 8,
                    paddingBottom: 6,
                    borderBottom:
                      idx < Math.min(evolutionProposals.length, 3) - 1
                        ? '1px solid rgba(251,191,36,0.2)'
                        : 'none',
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'flex-start',
                      gap: 6,
                      marginBottom: 4,
                    }}
                  >
                    <span style={{ flex: 1, color: '#E5E7EB', lineHeight: 1.35 }}>
                      {idx + 1}.
                      {p.kind === 'purpose_bind'
                        ? ' [顾问绑定] '
                        : p.kind === 'pilot_config'
                          ? ' [试点配置] '
                          : p.kind === 'sft_promote'
                            ? ' [微调晋升] '
                            : p.kind === 'knowledge_evolve'
                              ? ' [知识草稿] '
                              : p.kind === 'eval_coverage'
                                ? ' [评测缺口] '
                                : p.kind === 'fde_evolve'
                                  ? ' [交付提醒] '
                                  : p.kind === 'seed_qa'
                                    ? ' [标准答法] '
                                    : p.kind === 'habit_promotion'
                                      ? ' [习惯提醒] '
                                      : p.kind === 'persona_genome'
                                        ? ' [人格草稿] '
                                        : p.kind === 'factory_genome'
                                          ? ' [工厂草稿] '
                                          : p.kind === 'fde_genome'
                                            ? ' [交付草稿] '
                                            : p.kind === 'eval_genome'
                                              ? ' [评测草稿] '
                                              : p.kind === 'context_genome'
                                                ? ' [上下文草稿] '
                                                : p.kind === 'memory_genome'
                                                  ? ' [记忆草稿] '
                                                  : ' '}
                      {p.title || p.id}
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        void decideEvolutionProposal('approve', p.id).then((ok) => {
                          if (!ok) {
                            window.alert('同意未生效，请看小朱面板底部红色提示');
                          }
                        });
                      }}
                      style={{
                        fontSize: 10,
                        padding: '2px 6px',
                        borderRadius: 4,
                        border: '1px solid rgba(52,211,153,0.4)',
                        background: 'transparent',
                        color: '#6EE7B7',
                        cursor: 'pointer',
                        flexShrink: 0,
                      }}
                    >
                      同意
                    </button>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        const reason =
                          window.prompt('拒绝原因（必填，写入台账）', '') || '';
                        if (!reason.trim()) {
                          // 与 EvolutionStatus 一致：取消/空原因要有可见反馈，避免「点了没反应」
                          window.alert('拒绝必须填写原因');
                          return;
                        }
                        void decideEvolutionProposal(
                          'reject',
                          p.id,
                          undefined,
                          reason.trim(),
                        ).then((ok) => {
                          if (ok) {
                            window.alert('已拒绝，提案已从待确认列表移除');
                          } else {
                            window.alert('拒绝未生效，请看小朱面板底部红色提示');
                          }
                        });
                      }}
                      style={{
                        fontSize: 10,
                        padding: '2px 6px',
                        borderRadius: 4,
                        border: '1px solid rgba(248,113,113,0.4)',
                        background: 'transparent',
                        color: '#FCA5A5',
                        cursor: 'pointer',
                        flexShrink: 0,
                      }}
                    >
                      拒绝
                    </button>
                  </div>
                  <div style={{ color: '#D1D5DB', fontSize: 10, lineHeight: 1.4 }}>
                    {p.meaning || p.summary || '（无说明）'}
                  </div>
                  {p.detail ? (
                    <div
                      style={{
                        color: '#9CA3AF',
                        fontSize: 10,
                        marginTop: 2,
                        lineHeight: 1.35,
                        wordBreak: 'break-word',
                      }}
                    >
                      内容：{p.detail}
                    </div>
                  ) : null}
                  {p.approve_effect ? (
                    <div style={{ color: '#A7F3D0', fontSize: 10, marginTop: 2 }}>
                      同意→{p.approve_effect.replace(/^同意→/, '')}
                    </div>
                  ) : null}
                  {p.recommend ? (
                    <div style={{ color: '#FCD34D', fontSize: 10, marginTop: 2 }}>
                      建议：{p.recommend}
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          )}

          {isActive && (
            <div
              style={{
                margin: '8px 12px',
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                fontSize: 12,
                color: '#9CA3AF',
              }}
            >
              <Loader2 size={14} className="animate-spin" />
              <span>{statusText[status]}</span>
            </div>
          )}

          {handoffCard && (
            <div
              data-no-drag
              style={{
                margin: '4px 12px 8px',
                padding: '10px 12px',
                borderRadius: 8,
                background: handoffCard.denied
                  ? 'rgba(239,68,68,0.12)'
                  : 'rgba(59,130,246,0.12)',
                border: handoffCard.denied
                  ? '1px solid rgba(239,68,68,0.35)'
                  : '1px solid rgba(59,130,246,0.35)',
                fontSize: 12,
                color: handoffCard.denied ? '#FECACA' : '#BFDBFE',
              }}
            >
              {handoffCard.denied ? (
                <div style={{ lineHeight: 1.4 }}>{handoffCard.label}</div>
              ) : (
                <>
                  <div style={{ marginBottom: 8, lineHeight: 1.4 }}>
                    需要的话我可以带你过去；点一下才会跳转，不会替你点部署或审批。
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      navigate(handoffCard.route);
                      setHandoffCard(null);
                    }}
                    style={{
                      padding: '6px 12px',
                      borderRadius: 6,
                      border: 'none',
                      background: '#2563EB',
                      color: '#fff',
                      cursor: 'pointer',
                      fontSize: 12,
                    }}
                  >
                    {handoffCard.label}
                  </button>
                </>
              )}
            </div>
          )}

          <div
            data-no-drag
            style={{
              padding: '8px 12px 12px',
              display: 'flex',
              alignItems: 'flex-end',
              gap: 8,
              borderTop: '1px solid rgba(48,54,61,0.3)',
            }}
          >
            <textarea
              rows={2}
              value={draft}
              placeholder={
                ratedLast === 'bad'
                  ? '不对，应该是…（回车换行；⌘/Ctrl+回车发送）'
                  : '问平台怎么建…（回车换行；⌘/Ctrl+回车发送）'
              }
              style={{
                flex: 1,
                minHeight: 52,
                maxHeight: 120,
                padding: '8px 10px',
                background: 'rgba(48,54,61,0.5)',
                border: '1px solid rgba(48,54,61,0.8)',
                borderRadius: 8,
                fontSize: 13,
                color: '#E5E7EB',
                outline: 'none',
                resize: 'vertical',
                lineHeight: 1.4,
                fontFamily: 'inherit',
              }}
              disabled={status === 'thinking'}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                // 回车换行；⌘/Ctrl+回车才发送（避免误发）
                if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
                  e.preventDefault();
                  submitDraft();
                }
              }}
            />
            <button
              type="button"
              title="发送（⌘/Ctrl+回车）"
              disabled={status === 'thinking' || !draft.trim()}
              onClick={() => submitDraft()}
              style={{
                width: 36,
                height: 36,
                borderRadius: 8,
                border: '1px solid rgba(96,165,250,0.45)',
                background:
                  status === 'thinking' || !draft.trim()
                    ? 'rgba(48,54,61,0.4)'
                    : 'rgba(37,99,235,0.35)',
                color: '#93C5FD',
                cursor:
                  status === 'thinking' || !draft.trim() ? 'not-allowed' : 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              <Send size={14} />
            </button>
          </div>
        </>
      )}

      {error && (
        <div
          style={{
            margin: '0 12px 8px',
            padding: '6px 10px',
            background: 'rgba(239,68,68,0.1)',
            borderRadius: 8,
            fontSize: 11,
            color: '#FCA5A5',
          }}
        >
          {error}
        </div>
      )}

      <audio ref={audioRef} style={{ display: 'none' }} />
    </div>
  );
}
