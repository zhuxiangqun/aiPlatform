/**
 * 测真报告大白话：把机器码理由/修复建议翻成用户可读中文。
 * 用于展示已落盘的旧报告（后端新报告也会写大白话；此处双保险）。
 */

function humanizeToken(tok: string): string | null {
  const t = String(tok || '').trim();
  if (!t) return null;
  if (/[\u4e00-\u9fff]/.test(t) && !t.includes(':')) return t;

  let m = t.match(/^no_platform_handler:(.+)$/);
  if (m) return `平台找不到可执行能力「${m[1].trim()}」（没有对应实现）`;

  m = t.match(/^prompt_skill_skip_structured_asserts:(.+)$/);
  if (m) return `「${m[1].trim()}」只是提示词技能，没法做字段级校验，本条已跳过`;

  m = t.match(/^prompt_only_skill_soft_pass:(.+)$/);
  if (m) return `「${m[1].trim()}」是对话型技能，结构化断言已按软通过处理`;

  m = t.match(/^suggested_platform_skill:(.+)$/);
  if (m) return `建议改用平台已有能力「${m[1].trim()}」`;

  m = t.match(/^unknown_platform_assert:(.+)$/);
  if (m) {
    const typ = m[1].trim();
    if (typ === 'platform.result.contains') {
      return '测试写了平台还不认识的检查「结果应包含某内容」，无法按预期做拒绝校验';
    }
    return `测试写了平台还不认识的检查「${typ}」，无法执行`;
  }

  m = t.match(/^missing:(.+)$/);
  if (m) return `返回结果里缺少字段「${m[1].trim()}」`;

  if (t === 'no_platform_handler') return '平台找不到对应的可执行能力';
  if (t === 'case_timeout') return '这条用例执行超时';
  if (t === 'empty_reply') return '技能没有返回有效内容';
  if (t === 'missing_agent_app' || t === 'missing_skill') {
    return '缺少被测应用或技能，环境不完整，已跳过';
  }
  if (
    t.startsWith('stage:')
    || t === 'wizard_io:ok'
    || t === 'result_sections:ok'
    || t.startsWith('contains:')
    || t.startsWith('field_')
    || t.startsWith('status_in:')
    || t.startsWith('assert:')
  ) {
    return null;
  }
  return null;
}

/** 理由 / evidence 大白话。 */
export function humanizeTrueTestReason(blob: unknown, failures?: unknown): string {
  const parts: string[] = [];
  if (Array.isArray(failures)) {
    for (const f of failures) {
      const h = humanizeToken(String(f));
      if (h) parts.push(h);
      else if (String(f || '').trim()) {
        const raw = String(f).trim();
        parts.push(/[\u4e00-\u9fff]/.test(raw) ? raw : `检查未通过（${raw}）`);
      }
    }
  }
  const text = String(blob || '').trim();
  if (text && parts.length === 0) {
    for (const seg of text.split(/[;；]\s*/)) {
      const h = humanizeToken(seg);
      if (h) parts.push(h);
      else if (seg.trim() && /[\u4e00-\u9fff]/.test(seg)) parts.push(seg.trim());
      else if (
        seg.trim()
        && !seg.startsWith('stage:')
        && seg !== 'wizard_io:ok'
        && seg !== 'result_sections:ok'
        && !seg.startsWith('contains:')
        && !seg.startsWith('field_')
        && !seg.startsWith('status_in:')
        && !seg.startsWith('assert:')
      ) {
        parts.push(`检查未通过（${seg.trim()}）`);
      }
    }
  }
  const out = [...new Set(parts)].slice(0, 6);
  if (!out.length) {
    if (text && /[\u4e00-\u9fff]/.test(text) && !text.includes('no_platform_handler')) return text;
    const segs = text.split(/[;；]\s*/);
    if (
      text
      && segs.every(
        (s) =>
          !s.trim()
          || s.startsWith('stage:')
          || s === 'wizard_io:ok'
          || s === 'result_sections:ok'
          || s.startsWith('contains:')
          || s.startsWith('field_')
          || s.startsWith('status_in:')
          || s.startsWith('assert:'),
      )
    ) {
      return '检查通过';
    }
    return '暂无说明';
  }
  return out.join('；');
}

/** Bug 标题大白话。 */
export function humanizeTrueTestBugTitle(title: unknown): string {
  const t = String(title || '').trim();
  let m = t.match(/^平台无 handler:\s*(.+)$/i);
  if (m) return `缺少可执行能力「${m[1].trim()}」`;
  m = t.match(/^测真未通过:\s*(.+)$/);
  if (m) return `测真未通过（${m[1].trim()}）`;
  // 旧 suggested_fix 整段误塞进 title 时不改
  return t || '未命名问题';
}

/** 修复建议大白话（旧报告里的「按 asserts/execution=…」）。 */
export function humanizeTrueTestFix(text: unknown): string {
  const raw = String(text || '').trim();
  if (!raw) return '按测真失败原因修复对应能力或页面后重跑。';

  if (/[\u4e00-\u9fff]/.test(raw) && !/asserts\/execution=|failures=\[|no_platform_handler:|media_skill_handlers|quality_gate\.normalize/.test(raw)) {
    return raw;
  }

  const skill =
    raw.match(/no_platform_handler:([^\s;`']+)/)?.[1]
    || raw.match(/Skill\s*[`']([^`']+)[`']/)?.[1]
    || raw.match(/平台无 handler:\s*([a-z0-9_]+)/i)?.[1]
    || '';
  const suggested =
    raw.match(/suggested_platform_skill:([^\s;`']+)/)?.[1]
    || raw.match(/平台媒体目录名\s*[`']?([a-z0-9_]+)/)?.[1]
    || '';

  if (skill || /no_platform_handler|平台无 handler|重命名\/映射为平台媒体/.test(raw)) {
    if (suggested) {
      return `「${skill || '该技能'}」不是平台已有的可执行能力。请改成「${suggested}」，或让 Agent 工程师按媒体技能规范重新生成后再测。`;
    }
    return `「${skill || '该技能'}」不是平台已有的可执行能力。请改成平台媒体目录里的标准名字，或让 Agent 工程师打开技能名规范化后重跑。`;
  }

  if (/unknown_platform_assert|platform\.result\.contains/.test(raw)) {
    return '测试用例写了平台还不支持的检查项。请让测试经理改成平台认识的检查（如拦截内网链接、限制文件大小），或重生用例后再测。';
  }

  if (/asserts\/execution=platform_check|execution=platform_check/.test(raw)) {
    return '平台侧校验未通过。请核对接线与防护规则（链接安全、上传大小/类型等），修好后重跑测真。';
  }
  if (/asserts\/execution=page_smoke|execution=page_smoke/.test(raw)) {
    return '页面组件或技能绑定不对。请检查前端页面与技能路由是否一致，修好后重跑。';
  }
  if (/asserts\/execution=skill_invoke|execution=skill_invoke/.test(raw)) {
    return '技能调用结果不符合预期。请检查对应技能实现与返回字段，修好后重跑测真。';
  }

  return humanizeTrueTestReason(raw);
}

/** 契约归因 reason 码 → 用户可读中文。 */
export function humanizeBlameReason(code: unknown): string {
  const c = String(code || '').trim();
  if (!c) return '';
  const map: Record<string, string> = {
    no_platform_handler: '缺少可执行能力（平台找不到对应实现）',
    missing_executable_capability: '编排/Agent 缺可执行能力',
    agent_as_skill: '用例把 Agent 当成了 Skill，应改为 ingress Skill',
    deterministic_agent_as_skill_remap: '用例把 Agent 当成了 Skill，改写后重测',
    unknown_assert_qa: '测试断言平台不认识，需改用例',
    page_smoke_bindings: '页面冒烟：组件或技能绑定不对',
    result_dashboard_frontend: '结果面板/前端展示结构不对',
    skill_or_conversation: '技能调用或对话结果不符合预期',
    heuristic_keywords: '按失败描述关键词推断责任',
    fallback_agent_app: '默认归因到 Agent 工程阶段',
    pytest_failed: '后端 pytest 失败',
    platform_check_skip: '平台侧校验（跳过归因）',
    platform_assert_ok_skip: '平台检查已通过（不归因）',
    deterministic_media_remap: '测试用例技能与题意错绑（责任在测试经理）；将改写用例后只重跑测试执行器',
    deterministic_assert_align: '测试断言字段名漂移（责任在测试经理）；将对齐后只重跑测试执行器',
    wrong_invoke_skill: '测试经理写的用例：invoke.skill 与题意角色不一致（非测试执行器实现问题）',
    deterministic_invoke_skill_realign:
      '测试经理写的用例技能绑错；将自动改写用例后只重跑测试执行器（不从测试经理/Agent 工程师重建）',
  };
  if (map[c]) return map[c];
  if (/[\u4e00-\u9fff]/.test(c)) return c;
  return c.replace(/_/g, ' ');
}

/**
 * 汇总某责任阶段的归因原因（按出现次数降序）。
 *
 * @returns 如「缺少可执行能力（16）；编排缺可执行能力（2）」
 */
export function summarizeBlameReasonsForAgent(
  blameByBug: Array<{ owner_agent_id?: string; reason?: string }> | undefined,
  agentId: string,
  maxReasons = 3,
): string {
  const aid = String(agentId || '').trim();
  if (!aid || !Array.isArray(blameByBug) || !blameByBug.length) return '';
  const counts = new Map<string, number>();
  for (const row of blameByBug) {
    if (String(row?.owner_agent_id || '').trim() !== aid) continue;
    const reason = String(row?.reason || '').trim();
    if (!reason) continue;
    counts.set(reason, (counts.get(reason) || 0) + 1);
  }
  const ranked = [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  return ranked
    .slice(0, Math.max(1, maxReasons))
    .map(([code, n]) => {
      const label = humanizeBlameReason(code);
      return n > 1 ? `${label}（${n}）` : label;
    })
    .join('；');
}
