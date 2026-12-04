import { useState } from 'react'
import { ChatBubble, Composer } from '../components/chat'
import { Icon } from '../components/icons'
import { Avatar, Badge, Button, IconButton, Input, Switch, Textarea } from '../components/ui/controls'
import { Dialog, DropdownMenu, ScrollArea, Select, Slider, Tabs, TabPanel, Tooltip } from '../components/ui/surfaces'

const options = [{ value: 'first', label: '示例一' }, { value: 'second', label: '示例二' }]

export default function Gallery() {
  const [option, setOption] = useState('first')
  const [level, setLevel] = useState(45)
  const [draft, setDraft] = useState('')
  const [active, setActive] = useState(false)
  return <div className="column"><h1>基础组件</h1>
    <h2>按钮和表单</h2>
    <div className="gallery-row">
      <Button>次要按钮</Button><Button variant="primary">主要按钮</Button><Button disabled>不可用</Button>
      <Tooltip text="新建对话示例"><IconButton aria-label="图标按钮示例"><Icon name="plus" /></IconButton></Tooltip>
    </div>
    <div className="gallery-row"><Input aria-label="单行输入" placeholder="单行输入" /><Textarea aria-label="多行输入" placeholder="多行输入" rows={2} />
      <Switch aria-label="示例开关" checked={active} onCheckedChange={setActive} />
    </div>
    <div className="gallery-row"><Select label="选项" options={options} value={option} onChange={setOption} />
      <Slider label="示例滑块" value={level} onChange={setLevel} /><output>{level}%</output>
    </div>
    <h2>菜单和弹层</h2>
    <div className="gallery-row">
      <Dialog title="组件确认" description="按 Esc 可以关闭此对话框，焦点会回到触发按钮。" trigger={<Button>打开对话框</Button>} />
      <DropdownMenu trigger={<Button>打开菜单</Button>} items={options.map(item => ({ ...item, run: () => setOption(item.value) }))} />
      <Avatar /><Badge>{active ? '已启用' : '已关闭'}</Badge>
    </div>
    <Tabs defaultValue="first" options={options} label="示例分页">
      <TabPanel value="first">第一页内容</TabPanel><TabPanel value="second">第二页内容</TabPanel>
    </Tabs>
    <h2>对话与滚动</h2>
    <ScrollArea>
      <ChatBubble message={{ id: 1, author: 'assistant', body: '**奶蛙助手** 可以显示 Markdown。' }} />
      <ChatBubble message={{ id: 2, author: 'user', body: '这是一条本地示例消息。' }} />
      <ChatBubble message={{ id: 3, author: 'assistant', body: '组件演示中的内容均为合成数据。' }} />
    </ScrollArea>
    <Composer draft={draft} busy={false} invalid={false} onDraft={setDraft} onSend={event => { event.preventDefault(); setDraft('') }} onStop={() => undefined} />
  </div>
}
