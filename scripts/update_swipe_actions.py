#!/usr/bin/env python3
"""Обновление свайп-действий для диалогов"""

import re

# Читаем файл
with open('apps/miniapp/src/app/text/page.tsx', 'r', encoding='utf-8') as f:
    content = f.read()

# Старый блок actions
old_pattern = r'''actions=\{\[
                    \{
                      label: dialog\.is_archived \? 'Разархивировать' : 'Архив',
                      icon: dialog\.is_archived \? '📤' : '.*?',
                      color: 'bg-blue-500/80 hover:bg-blue-500',
                      onClick: async \(\) => \{
                        try \{
                          const token = localStorage\.getItem\('mitai_token'\)
                          if \(!token\) return

                          const res = await fetch\(`/api/dialogs/\$\{dialog\.id\}`, \{
                            method: 'PATCH',
                            headers: \{
                              'Content-Type': 'application/json',
                              'Authorization': `Bearer \$\{token\}`
                            \},
                            body: JSON\.stringify\(\{
                              is_archived: !dialog\.is_archived
                            \}\)
                          \}\)

                          if \(res\.ok\) \{
                            // Обновляем список диалогов
                            setDialogs\(prev => prev\.map\(d =>
                              d\.id === dialog\.id
                                \? \{ \.\.\.d, is_archived: !d\.is_archived \}
                                : d
                            \)\)
                          \}
                        \} catch \(error\) \{
                          console\.error\('Error archiving dialog:', error\)
                        \}
                      \}
                    \},
                    \{
                      label: 'Удалить',
                      icon: '🗑️',
                      color: 'bg-red-500/80 hover:bg-red-500',
                      onClick: \(\) => \{
                        setDeleteDialogId\(dialog\.id\)
                      \}
                    \}
                  \]\}'''

# Новый блок
new_actions = '''actions={
                    dialog.is_archived
                      ? [
                          {
                            label: 'Вернуть',
                            icon: '📤',
                            color: 'bg-gradient-to-r from-[#06b6d4] to-[#0ea5e9] hover:from-[#0891b2] hover:to-[#0284c7]',
                            onClick: async () => {
                              try {
                                const token = localStorage.getItem('mitai_token')
                                if (!token) return

                                const res = await fetch(`/api/dialogs/${dialog.id}`, {
                                  method: 'PATCH',
                                  headers: {
                                    'Content-Type': 'application/json',
                                    'Authorization': `Bearer ${token}`
                                  },
                                  body: JSON.stringify({
                                    is_archived: false
                                  })
                                })

                                if (res.ok) {
                                  setDialogs(prev => prev.map(d => 
                                    d.id === dialog.id 
                                      ? { ...d, is_archived: false }
                                      : d
                                  ))
                                }
                              } catch (error) {
                                console.error('Error unarchiving dialog:', error)
                              }
                            }
                          },
                          {
                            label: 'Удалить',
                            icon: '🗑️',
                            color: 'bg-gradient-to-r from-[#f43f5e] to-[#ef4444] hover:from-[#dc2626] hover:to-[#dc2626]',
                            onClick: () => {
                              setDeleteDialogId(dialog.id)
                            }
                          }
                        ]
                      : [
                          {
                            label: 'Открыть',
                            icon: '🤖',
                            color: 'bg-gradient-to-r from-[#8b5cf6] to-[#7c3aed] hover:from-[#7c3aed] hover:to-[#6d28d9]',
                            onClick: () => {
                              switchToDialog(dialog.id)
                            }
                          },
                          {
                            label: 'Архив',
                            icon: '📦',
                            color: 'bg-gradient-to-r from-[#0ea5e9] to-[#06b6d4] hover:from-[#0284c7] hover:to-[#0891b2]',
                            onClick: async () => {
                              try {
                                const token = localStorage.getItem('mitai_token')
                                if (!token) return

                                const res = await fetch(`/api/dialogs/${dialog.id}`, {
                                  method: 'PATCH',
                                  headers: {
                                    'Content-Type': 'application/json',
                                    'Authorization': `Bearer ${token}`
                                  },
                                  body: JSON.stringify({
                                    is_archived: true
                                  })
                                })

                                if (res.ok) {
                                  setDialogs(prev => prev.map(d => 
                                    d.id === dialog.id 
                                      ? { ...d, is_archived: true }
                                      : d
                                  ))
                                }
                              } catch (error) {
                                console.error('Error archiving dialog:', error)
                              }
                            }
                          },
                          {
                            label: 'Удалить',
                            icon: '🗑️',
                            color: 'bg-gradient-to-r from-[#f43f5e] to-[#ef4444] hover:from-[#dc2626] hover:to-[#dc2626]',
                            onClick: () => {
                              setDeleteDialogId(dialog.id)
                            }
                          }
                        ]
                  }'''

# Простая замена строки с actions
# Находим строку 449-491 и заменяем её
lines = content.split('\n')
start_line = 448  # 0-indexed, line 449
end_line = 490    # 0-indexed, line 491

# Создаём новый контент
new_lines = lines[:start_line] + [new_actions] + lines[end_line+1:]
new_content = '\n'.join(new_lines)

# Записываем обратно
with open('apps/miniapp/src/app/text/page.tsx', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("✅ File updated successfully")