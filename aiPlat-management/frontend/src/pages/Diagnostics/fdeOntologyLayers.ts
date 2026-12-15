/**
 * 域上 AI-Native 三层运行时探针：语义 / 控制 / 服务。
 * 用真实工作台实况，禁止空勾「已建模」。
 */

export type OntologyLayerId = 'semantic' | 'control' | 'service';

export type OntologyLayerProbe = {
  id: OntologyLayerId;
  label: string;
  ok: boolean;
  evidence: string;
};

export type OntologyLayersInput = {
  /** 已绑业务域 */
  hasDomain: boolean;
  domainId?: string | null;
  /** 控制：过关句 / 场景 Eval / 诚实锁摘要 */
  hasPassWhen?: boolean;
  hasScenarioEval?: boolean;
  hasHonestyLocks?: boolean;
  /** 服务：可执行动作数 / 护栏或签收 */
  actionCount?: number;
  canaryPassed?: boolean;
  adopted?: boolean;
};

const LAYER_HELP: Record<OntologyLayerId, string> = {
  semantic: '对象/关系可组装（域已绑，模型能认词）',
  control: '规则·过关·Eval·诚实锁（模型知道何时停）',
  service: '受控动作可触发（审批/护栏/签收路径）',
};

/**
 * 三层探针（真证据）。
 *
 * Args:
 *   input: 工作台实况布尔与计数
 */
export function probeOntologyLayers(input: OntologyLayersInput): OntologyLayerProbe[] {
  const semanticOk = Boolean(input.hasDomain && String(input.domainId || '').trim());
  const controlOk = Boolean(
    input.hasPassWhen || input.hasScenarioEval || input.hasHonestyLocks,
  );
  const actionN = Number(input.actionCount || 0);
  const serviceOk = actionN > 0 || Boolean(input.canaryPassed) || Boolean(input.adopted);

  return [
    {
      id: 'semantic',
      label: '语义层',
      ok: semanticOk,
      evidence: semanticOk
        ? `已绑业务域 ${String(input.domainId).slice(0, 40)}`
        : '未见业务域绑定',
    },
    {
      id: 'control',
      label: '控制层',
      ok: controlOk,
      evidence: controlOk
        ? [
            input.hasPassWhen ? '有过关句' : '',
            input.hasScenarioEval ? '有场景Eval' : '',
            input.hasHonestyLocks ? '有诚实锁' : '',
          ]
            .filter(Boolean)
            .join('·')
        : '未见过关/Eval/诚实锁',
    },
    {
      id: 'service',
      label: '服务层',
      ok: serviceOk,
      evidence: serviceOk
        ? [
            actionN > 0 ? `动作${actionN}` : '',
            input.canaryPassed ? '护栏过' : '',
            input.adopted ? '已签收' : '',
          ]
            .filter(Boolean)
            .join('·')
        : '未见可执行动作/护栏/签收',
    },
  ];
}

export function ontologyLayerHelp(id: OntologyLayerId): string {
  return LAYER_HELP[id] || '';
}

/** pageData：三层齐/断在哪（≤100 字）。 */
export function formatOntologyLayersBrief(probes: OntologyLayerProbe[]): string {
  const open = probes.filter((p) => !p.ok);
  if (open.length === 0) return 'AI-Native三层：语义·控制·服务均有证据';
  if (open.length === probes.length) return 'AI-Native三层：语义·控制·服务均未见证据';
  return `AI-Native三层未齐：缺${open.map((p) => p.label).join('、')}`.slice(0, 100);
}

/** 是否可宣称「认词→判规则→调动作」闭环（三层全 ok）。 */
export function ontologyLayersClosed(probes: OntologyLayerProbe[]): boolean {
  return probes.length > 0 && probes.every((p) => p.ok);
}
