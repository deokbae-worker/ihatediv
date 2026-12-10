import { useState } from 'react'
import './MultiChannel.css'

interface Channel {
  id: string
  name: string
  icon: string
  status: 'active' | 'inactive'
}

const channels: Channel[] = [
  { id: 'youtube', name: '유튜브', icon: '📺', status: 'active' },
  { id: 'naver-blog', name: '네이버 블로그', icon: '📝', status: 'active' },
  { id: 'tistory', name: '티스토리', icon: '📰', status: 'active' },
  { id: 'instagram-reels', name: '인스타 릴스', icon: '🎬', status: 'active' },
]

export function MultiChannel() {
  const [selectedChannels, setSelectedChannels] = useState<string[]>(['youtube', 'naver-blog'])

  const toggleChannel = (channelId: string) => {
    setSelectedChannels((prev) =>
      prev.includes(channelId)
        ? prev.filter((id) => id !== channelId)
        : [...prev, channelId]
    )
  }

  return (
    <div className="multi-channel">
      <h2>다중 채널 지원</h2>
      
      <div className="channel-grid">
        {channels.map((channel) => (
          <div
            key={channel.id}
            className={`channel-card ${selectedChannels.includes(channel.id) ? 'selected' : ''}`}
            onClick={() => toggleChannel(channel.id)}
          >
            <span className="channel-icon">{channel.icon}</span>
            <span className="channel-name">{channel.name}</span>
          </div>
        ))}
      </div>

      <div className="selected-channels">
        <h3>선택된 채널</h3>
        <div className="channel-list">
          {selectedChannels.length === 0 ? (
            <p>채널을 선택해주세요</p>
          ) : (
            selectedChannels.map((channelId) => {
              const channel = channels.find((c) => c.id === channelId)
              return (
                <div key={channelId} className="selected-channel">
                  <span>{channel?.icon}</span>
                  <span>{channel?.name}</span>
                  <button onClick={() => toggleChannel(channelId)}>×</button>
                </div>
              )
            })
          )}
        </div>
      </div>
    </div>
  )
}