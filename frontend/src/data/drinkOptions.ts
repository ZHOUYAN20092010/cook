/**
 * 咖啡 / 调酒表单的候选项：只做输入建议（datalist），用户仍可填任意值。
 * 不放进后端：这些是「常见的叫法」，改文案不需要动接口。
 */
import type { DrinkKind } from '@/types'

export const COFFEE_METHODS = [
  '手冲',
  '意式浓缩',
  '美式',
  '拿铁',
  '卡布奇诺',
  '冷萃',
  '法压壶',
  '爱乐压',
  '摩卡壶',
  '虹吸',
  '冰滴',
]

export const COFFEE_ROASTS = ['浅烘', '中浅烘', '中烘', '中深烘', '深烘']

export const COFFEE_GRINDS = [
  '极细（意式）',
  '细（摩卡壶）',
  '中细（爱乐压）',
  '中细（手冲）',
  '中（手冲）',
  '中粗（法压）',
  '粗（冷萃）',
]

export const COFFEE_TAG_SUGGESTIONS = [
  '果酸',
  '花香',
  '柑橘',
  '坚果',
  '巧克力',
  '焦糖',
  '清爽',
  '醇厚',
  '口粮豆',
]

export const COCKTAIL_METHODS = ['摇匀', '搅拌', '直调', '搅打', '热饮']

export const COCKTAIL_BASES = [
  '金酒',
  '威士忌',
  '白朗姆',
  '黑朗姆',
  '伏特加',
  '龙舌兰',
  '白兰地',
  '味美思',
  '利口酒',
  '清酒',
  '无酒精',
]

export const COCKTAIL_GLASSES = [
  '马天尼杯',
  '古典杯',
  '高球杯',
  '可林杯',
  '玛格丽特杯',
  '香槟碟',
  '铜杯',
  '热饮杯',
]

export const COCKTAIL_ICE = ['大冰块', '方冰', '碎冰', '无冰']

export const COCKTAIL_GARNISHES = [
  '柠檬皮',
  '柠檬片',
  '青柠角',
  '橙皮',
  '橄榄',
  '樱桃',
  '薄荷叶',
  '盐边',
  '糖边',
]

export const COCKTAIL_TAG_SUGGESTIONS = [
  '清爽',
  '酸甜',
  '微苦',
  '烈',
  '果味',
  '草本',
  '气泡',
  '适合夏天',
]

export function methodsFor(kind: DrinkKind): string[] {
  return kind === 'coffee' ? COFFEE_METHODS : COCKTAIL_METHODS
}

export function tagsFor(kind: DrinkKind): string[] {
  return kind === 'coffee' ? COFFEE_TAG_SUGGESTIONS : COCKTAIL_TAG_SUGGESTIONS
}
