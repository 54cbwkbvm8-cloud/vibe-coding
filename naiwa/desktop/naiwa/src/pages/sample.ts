import type { Message } from '../state/conversation'

const question = '能用例子解释进程和线程的区别吗？'
const answer = '### 先看它们是否共享内存\n\n**进程**通常拥有独立的地址空间，**线程**则共享所属进程的资源。两者最重要的区别在于隔离程度。\n\n| 概念 | 地址空间 | 适合场景 |\n| --- | --- | --- |\n| 进程 | 相互隔离 | 独立运行桌宠和助手 |\n| 线程 | 共享内存 | 等待网络时保持界面响应 |\n\n### 一个读数示例\n\n下面的任务同属一个进程，可以共享计数器。假设独立工作量为 $T$，并行效率的简化表达为：\n\n$$\nT_n \\approx \\frac{T}{n}\n$$\n\n```python\nfrom concurrent.futures import ThreadPoolExecutor\n\nwith ThreadPoolExecutor(max_workers=2) as pool:\n    print(list(pool.map(lambda n: n ** 2, [2, 3])))\n```\n\n> 需要隔离时优先考虑进程，需要共享状态时再考虑线程。'

export function syntheticConversation(count: number): Message[] {
  return Array.from({ length: count }, (_, index): Message => ({
    id: index + 1,
    author: index % 2 ? 'assistant' : 'user',
    body: index % 2 ? answer : question,
  }))
}
