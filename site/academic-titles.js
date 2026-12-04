// Title-specific edits take precedence when a machine translation changes the meaning.
export const revisedTitles = new Map([
  ["Structural basis of substrate recognition and transport in bacterial anion:cation symporter proteins",
    "细菌阴离子与阳离子同向转运蛋白识别和转运底物的结构基础"],
  ["Identifying genetic regulations on immune cell type proportions and their impacts on autoimmune diseases",
    "解析各类免疫细胞比例的遗传调控及其对自身免疫性疾病的影响"],
  ["DeHierTAD: A novel algorithm for decoding deeply hierarchical TADs using Hi-C data",
    "DeHierTAD：利用 Hi-C 数据解析拓扑关联域多层嵌套结构的新算法"],
  ["AI-assisted research needs a decision record, not just a disclosure",
    "AI 辅助研究除了披露使用情况，还应记录决策过程"],
  ["Systematic comparison of color representations between humans and deep neural networks: Towards predicting human color perception in a vast color space",
    "系统比较人类与深度神经网络的颜色表征，探索如何在广阔色彩空间中预测人类色觉"],
  ["A little ignorance can make AIs more creative",
    "适度的无知可能让人工智能更具创造力"],
  ["Gaia poised to reveal a trove of giant planets",
    "盖亚有望揭示大量巨行星"],
]);

// Restrict corrections to source terms with an unambiguous biomedical meaning.
const terminology = [
  [/\bimmune cell type proportions\b/i, /免疫细胞类型比例/g, "各类免疫细胞所占比例"],
  [/\bgenetic regulation(s)?\b/i, /遗传规则/g, "遗传调控"],
  [/\bautoimmune diseases?\b/i, /自身免疫疾病/g, "自身免疫性疾病"],
  [/\bsynaptic plasticity\b/i, /突触塑性/g, "突触可塑性"],
  [/\bgene expression\b/i, /基因表达式/g, "基因表达"],
  [/\bdeep neural networks?\b/i, /深神经网络/g, "深度神经网络"],
];

export function refineTerms(source, chinese) {
  for (const [english, literal, preferred] of terminology) {
    if (english.test(source)) chinese = chinese.replace(literal, preferred);
  }
  return chinese;
}
