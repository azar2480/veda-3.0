import React, { useState, useRef, useEffect } from 'react';
import { FiChevronDown, FiX } from 'react-icons/fi';

const MultiSelect = ({
  options: rawOptions = [],
  value = [],
  onChange,
  placeholder = "Select options...",
  labelKey = 'name',
  valueKey = 'id',
  themeStyles = {},
  className = ""
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const dropdownRef = useRef(null);

  // Ensure options is always an array
  const options = Array.isArray(rawOptions) ? rawOptions : [];

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setIsOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const filteredOptions = options.filter(option =>
    option && typeof option === 'object' && option[labelKey]?.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const handleSelect = (option) => {
    const optionValue = option[valueKey];
    const currentValue = value || [];
    const newValue = currentValue.includes(optionValue)
      ? currentValue.filter(v => v !== optionValue)
      : [...currentValue, optionValue];
    onChange(newValue);
  };

  const handleRemove = (optionValue, e) => {
    e.stopPropagation();
    const currentValue = value || [];
    onChange(currentValue.filter(v => v !== optionValue));
  };

  const getSelectedLabels = () => {
    const currentValue = value || [];
    return options
      .filter(option => option && typeof option === 'object' && currentValue.includes(option[valueKey]))
      .map(option => option[labelKey]);
  };

  return (
    <div className={`multi-select ${className}`} ref={dropdownRef} style={{ position: 'relative' }}>
      <div
        onClick={() => setIsOpen(!isOpen)}
        style={{
          minHeight: '40px',
          padding: '8px 12px',
          border: `1px solid ${themeStyles.border || '#ccc'}`,
          borderRadius: '6px',
          backgroundColor: themeStyles.inputBg || '#fff',
          color: themeStyles.color || '#000',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '4px'
        }}
      >
        {((value || []).length === 0) ? (
          <span style={{ color: themeStyles.muted || '#666' }}>{placeholder}</span>
        ) : (
          getSelectedLabels().map((label, index) => {
            const currentValue = value || [];
            const selectedOptions = (options || []).filter(option => currentValue.includes(option[valueKey]));
            const optionValue = selectedOptions[index]?.[valueKey];
            return (
              <span
                key={optionValue}
                style={{
                  backgroundColor: `${themeStyles.accent || '#007bff'}20`,
                  color: themeStyles.accent || '#007bff',
                  padding: '2px 6px',
                  borderRadius: '12px',
                  fontSize: '12px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px'
                }}
              >
                {label}
                <FiX
                  size={12}
                  style={{ cursor: 'pointer' }}
                  onClick={(e) => handleRemove(optionValue, e)}
                />
              </span>
            );
          })
        )}
        <FiChevronDown
          size={16}
          style={{
            marginLeft: 'auto',
            transform: isOpen ? 'rotate(180deg)' : 'rotate(0deg)',
            transition: 'transform 0.2s'
          }}
        />
      </div>

      {isOpen && (
        <div
          style={{
            position: 'absolute',
            top: '100%',
            left: 0,
            right: 0,
            maxHeight: '200px',
            overflowY: 'auto',
            border: `1px solid ${themeStyles.border || '#ccc'}`,
            borderTop: 'none',
            borderRadius: '0 0 6px 6px',
            backgroundColor: themeStyles.cardBg || '#fff',
            zIndex: 1000,
            boxShadow: '0 4px 6px rgba(0,0,0,0.1)'
          }}
        >
          <div style={{ padding: '8px', borderBottom: `1px solid ${themeStyles.border || '#eee'}` }}>
            <input
              type="text"
              placeholder="Search..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              style={{
                width: '100%',
                padding: '6px 8px',
                border: `1px solid ${themeStyles.border || '#ccc'}`,
                borderRadius: '4px',
                backgroundColor: themeStyles.inputBg || '#fff',
                color: themeStyles.color || '#000',
                fontSize: '14px'
              }}
              onClick={(e) => e.stopPropagation()}
            />
          </div>

          {filteredOptions.length === 0 ? (
            <div style={{
              padding: '12px',
              textAlign: 'center',
              color: themeStyles.muted || '#666',
              fontSize: '14px'
            }}>
              No options found
            </div>
          ) : (
            filteredOptions.map((option) => {
              const optionValue = option[valueKey];
              const isSelected = (value || []).includes(optionValue);

              return (
                <div
                  key={optionValue}
                  onClick={() => handleSelect(option)}
                  style={{
                    padding: '8px 12px',
                    cursor: 'pointer',
                    backgroundColor: isSelected ? `${themeStyles.accent || '#007bff'}10` : 'transparent',
                    color: themeStyles.color || '#000',
                    borderBottom: `1px solid ${themeStyles.border || '#eee'}`,
                    display: 'flex',
                    alignItems: 'center',
                    gap: '8px'
                  }}
                  onMouseEnter={(e) => {
                    e.target.style.backgroundColor = isSelected ?
                      `${themeStyles.accent || '#007bff'}20` :
                      themeStyles.hoverBg || '#f8f9fa';
                  }}
                  onMouseLeave={(e) => {
                    e.target.style.backgroundColor = isSelected ?
                      `${themeStyles.accent || '#007bff'}10` :
                      'transparent';
                  }}
                >
                  <input
                    type="checkbox"
                    checked={isSelected}
                    onChange={() => {}} // Handled by onClick
                    style={{ margin: 0 }}
                  />
                  <span>{option[labelKey]}</span>
                </div>
              );
            })
          )}
        </div>
      )}
    </div>
  );
};

export default MultiSelect;