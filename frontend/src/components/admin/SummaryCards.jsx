import React from 'react';
import { FiHelpCircle, FiThumbsUp, FiThumbsDown, FiAlertTriangle } from 'react-icons/fi';

const SummaryCards = ({
  totalQuestions = 0,
  totalLikes = 0,
  totalDislikes = 0,
  activeIssues = 0,
  themeStyles = {},
  onMetricClick = () => {}
}) => {
  const cards = [
    {
      title: 'Total Questions',
      value: totalQuestions,
      icon: FiHelpCircle,
      color: themeStyles.accent || '#007bff',
      tab: 'questions'
    },
    {
      title: 'Total Likes',
      value: totalLikes,
      icon: FiThumbsUp,
      color: '#28a745',
      tab: 'feedback'
    },
    {
      title: 'Total Dislikes',
      value: totalDislikes,
      icon: FiThumbsDown,
      color: '#dc3545',
      tab: 'feedback'
    },
    {
      title: 'Active Issues',
      value: activeIssues,
      icon: FiAlertTriangle,
      color: '#ffc107',
      tab: 'dislike'
    }
  ];

  return (
    <div style={{
      display: 'grid',
      gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))',
      gap: '1rem',
      marginBottom: '2rem'
    }}>
      {cards.map((card, index) => {
        const IconComponent = card.icon;
        return (
          <div
            key={index}
            onClick={() => onMetricClick(card.tab)}
            style={{
              background: themeStyles.cardBg,
              borderRadius: '12px',
              padding: '1.5rem',
              boxShadow: `0 2px 8px ${themeStyles.shadow || 'rgba(0,0,0,0.1)'}`,
              border: `1px solid ${themeStyles.border}`,
              cursor: 'pointer',
              transition: 'all 0.2s ease',
              display: 'flex',
              alignItems: 'center',
              gap: '1rem'
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.transform = 'translateY(-2px)';
              e.currentTarget.style.boxShadow = `0 4px 12px ${themeStyles.shadow || 'rgba(0,0,0,0.15)'}`;
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.transform = 'translateY(0)';
              e.currentTarget.style.boxShadow = `0 2px 8px ${themeStyles.shadow || 'rgba(0,0,0,0.1)'}`;
            }}
          >
            <div style={{
              background: `${card.color}20`,
              borderRadius: '8px',
              padding: '0.75rem',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center'
            }}>
              <IconComponent size={24} color={card.color} />
            </div>
            <div style={{ flex: 1 }}>
              <h3 style={{
                margin: '0 0 0.25rem 0',
                fontSize: '0.875rem',
                fontWeight: '500',
                color: themeStyles.muted || '#6b7280',
                textTransform: 'uppercase',
                letterSpacing: '0.05em'
              }}>
                {card.title}
              </h3>
              <p style={{
                margin: 0,
                fontSize: '2rem',
                fontWeight: '700',
                color: themeStyles.color,
                lineHeight: 1
              }}>
                {card.value.toLocaleString()}
              </p>
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default SummaryCards;