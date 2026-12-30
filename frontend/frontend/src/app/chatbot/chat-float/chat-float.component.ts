/*
 * Copyright (c) 2014-2026 Bjoern Kimminich & the OWASP Juice Shop contributors.
 * SPDX-License-Identifier: MIT
 */

import { Component, ChangeDetectionStrategy, signal, viewChild, inject, ElementRef, afterNextRender, Injector, runInInjectionContext } from '@angular/core'
import { MatButtonModule } from '@angular/material/button'
import { MatIconModule } from '@angular/material/icon'
import { TranslateModule } from '@ngx-translate/core'
import { ConfigurationService } from '../../Services/configuration.service'
import { ChatService } from '../../Services/chat.service'
import { ChatInputBoxComponent } from '../chat-input-box/chat-input-box.component'
import { type ChatMessage } from '../chat.model'

@Component({
  standalone: true,
  selector: 'app-chat-float',
  templateUrl: './chat-float.component.html',
  styleUrls: ['./chat-float.component.scss'],
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    MatButtonModule,
    MatIconModule,
    TranslateModule,
    ChatInputBoxComponent
  ]
})
export class ChatFloatComponent {
  private readonly chatService = inject(ChatService)
  private readonly configurationService = inject(ConfigurationService)
  private readonly injector = inject(Injector)
  private readonly chatWindow = viewChild<ElementRef<HTMLDivElement>>('chatWindow')
  private readonly chatInput = viewChild(ChatInputBoxComponent)

  open = signal(false)
  messages = signal<ChatMessage[]>([])
  isLoading = signal(false)
  messageInput = signal('')
  chatBotName = signal('Juicy the Smart Assistant')

  constructor () {
    this.configurationService.getApplicationConfiguration().subscribe({
      next: (config) => {
        if (config?.application?.chatBot?.name) {
          this.chatBotName.set(config.application.chatBot.name)
        }
      },
      error: (err) => { console.log(err) }
    })
  }

  toggle () {
    this.open.update(prev => !prev)
    if (this.open()) {
      this.scrollToBottom()
      this.chatInput()?.focus()
    }
  }

  async sendMessage (content: string) {
    if (!content || this.isLoading()) return

    this.messageInput.set('')
    this.messages.update(prev => [...prev, { role: 'user', content }])
    await this.streamAssistantReply()
  }

  private async streamAssistantReply () {
    this.isLoading.set(true)
    this.scrollToBottom()

    const assistantIndex = this.messages().length
    this.messages.update(prev => [...prev, { role: 'assistant', content: '' }])

    const apiMessages = this.messages()
      .slice(0, -1)
      .filter(m => !m.error)
      .map(m => ({ role: m.role, content: m.content }))

    const stream = this.chatService.streamMessages(apiMessages)
    for await (const chunk of stream) {
      if (chunk.error) {
        this.messages.update(prev => {
          const updated = [...prev]
          updated[assistantIndex] = {
            role: 'assistant',
            content: 'CHATBOT_ERROR_LLM_UNREACHABLE',
            error: true
          }
          return updated
        })
        this.scrollToBottom()
        break
      }
      if (chunk.deltaContent) {
        this.messages.update(prev => {
          const updated = [...prev]
          updated[assistantIndex] = {
            ...updated[assistantIndex],
            content: updated[assistantIndex].content + chunk.deltaContent
          }
          return updated
        })
        this.scrollToBottom()
      }
    }
    this.isLoading.set(false)
    this.chatInput()?.focus()
  }

  private scrollToBottom () {
    runInInjectionContext(this.injector, () => {
      afterNextRender(() => {
        const el = this.chatWindow()?.nativeElement
        if (el) {
          el.scrollTop = el.scrollHeight
        }
      })
    })
  }
}
