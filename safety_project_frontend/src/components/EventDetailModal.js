// src/components/EventDetailModal.js - Updated for automatic report generation

import React, { useState, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import './EventDetailModal.css';
import { useTranslation } from '../contexts/TranslationContext';
import { API_BASE_URL } from '../apiConfig';

const EventDetailModal = ({ event, onClose }) => {
  const { t, language } = useTranslation();
  const [report, setReport] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');

  // This useEffect hook is the core of the new logic.
  // It runs automatically whenever the 'event' prop changes (i.e., when the modal opens).
  useEffect(() => {
    // Only run if there is an event to show.
    if (event) {
      const generateReport = async () => {
        setIsLoading(true);
        setError('');
        setReport('');
        try {
          const response = await fetch(`${API_BASE_URL}/events/${event.id}/report?language=${language}`);
          if (!response.ok) {
            throw new Error(t('error_generate_report'));
          }
          const data = await response.json();
          setReport(data.report_text);
        } catch (err) {
          setError(err.message);
        } finally {
          setIsLoading(false);
        }
      };

      generateReport(); // Call the function immediately.
    }
  }, [event, language, t]); // Dependency array ensures this runs when the modal opens or language changes.

  if (!event) return null; // Don't render anything if there's no event.

  const snapshotUrl = event.snapshot_path ? `${API_BASE_URL.replace('/api/v1', '')}/${event.snapshot_path}` : null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content report-modal" onClick={(e) => e.stopPropagation()}>
        <button className="modal-close-button" onClick={onClose}>&times;</button>
        <h2>{t('event_details_for_id', { event_id: event.id })}</h2>
        
        <div className="event-details-grid">
          <div><strong>{t('event_timestamp')}:</strong> {new Date(event.timestamp).toLocaleString()}</div>
          <div><strong>{t('event_type')}:</strong> {event.event_type}</div>
          <div><strong>{t('event_severity')}:</strong> {event.severity}</div>
          <div><strong>{t('event_track_id')}:</strong> {event.track_id || 'N/A'}</div>
        </div>

        {snapshotUrl && (
          <div className="snapshot-container">
            <img src={snapshotUrl} alt={`${t('snapshot_for_event')} ${event.id}`} />
          </div>
        )}

        <div className="report-section">
          <h3>{t('ai_powered_report_header')}</h3>
          {error && <p className="error-message">{error}</p>}
          
          {/* Show a loading message automatically */}
          {isLoading && <p>{t('generating_button')}</p>}

          {/* Display the report once it's loaded */}
          {!isLoading && report && (
            <div className="report-text">
              <ReactMarkdown>{report}</ReactMarkdown>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default EventDetailModal;