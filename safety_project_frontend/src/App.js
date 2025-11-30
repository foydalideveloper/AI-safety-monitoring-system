// src/App.js - THE FINAL, COMPLETE, AND CORRECT VERSION

import React, { useState, useEffect, useCallback } from 'react';
import './App.css';
import { useTranslation } from './contexts/TranslationContext';
import EventDetailModal from './components/EventDetailModal';
import DynamicChart from './components/DynamicChart';
import { API_BASE_URL } from './apiConfig';

import useWebSocket, { ReadyState } from 'react-use-websocket';

// Helper component for rendering data tables
// --- DataTable Component (NOW USES TRANSLATIONS) ---
const DataTable = ({ data }) => {
  const { t } = useTranslation();
  if (!data || data.length === 0) return null;
  
  const originalHeaders = Object.keys(data[0]);
  const translatedHeaders = originalHeaders.map(header => 
    t(`column_${header.toLowerCase()}`, { fallback: header.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase()) })
  );
  
  return (
    <div className="data-table-container" style={{marginTop: '20px'}}>
      <h4>{t('detailed_data_header')}</h4>
      <table>
        <thead>
          <tr>
            {translatedHeaders.map((header, index) => <th key={index}>{header}</th>)}
          </tr>
        </thead>
        <tbody>
          {data.map((row, i) => (
            <tr key={i}>
              {originalHeaders.map(header => (
                <td key={header}>
                  {/* Translate day_of_week numbers (0-6) to day names */}
                  {header.toLowerCase().includes('day_of_week') 
                    ? t(String(row[header]), {fallback: String(row[header])}) 
                    : String(row[header])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
// --- Video Analysis Tab Component ---
function VideoAnalysisTab({ onAnalysisComplete }) {
  const { t, language, setLanguage } = useTranslation();
  const [selectedFile, setSelectedFile] = useState(null);
  // REMOVED the conflicting 'isLoading' state. 'jobStatus' is now the single source of truth.
  const [jobStatus, setJobStatus] = useState('');
  const [confidence, setConfidence] = useState(0.4);
  const [zones, setZones] = useState('');
  const [mapWidth, setMapWidth] = useState(1920);
  const [mapHeight, setMapHeight] = useState(1080);
  const [jobId, setJobId] = useState(null);
  const [jobProgress, setJobProgress] = useState(0);

  useEffect(() => {
    if (jobId && jobStatus === 'processing') {
      const intervalId = setInterval(async () => {
        try {
          const response = await fetch(`${API_BASE_URL}/videos/status/${jobId}`);
          if (!response.ok) { throw new Error('Status check failed'); }
          const data = await response.json();
          setJobProgress(data.progress);
          if (data.status === 'completed') {
            setJobStatus('completed'); clearInterval(intervalId);
            setTimeout(() => onAnalysisComplete(), 1000);
          } else if (data.status === 'failed') {
            setJobStatus('failed'); clearInterval(intervalId);
          }
        } catch (error) { console.error('Polling error:', error); setJobStatus('failed'); clearInterval(intervalId); }
      }, 2000);
      return () => clearInterval(intervalId);
    }
  }, [jobId, jobStatus, onAnalysisComplete]);

  const handleFileChange = (e) => { setSelectedFile(e.target.files[0]); setJobId(null); setJobStatus(''); setJobProgress(0); };
  
  const handleUpload = async () => {
    if (!selectedFile) { alert('Please select a video file first.'); return; }
    // Set the single status to 'uploading'. This will control the entire UI.
    setJobStatus('uploading'); 
    setJobProgress(0);

    const formData = new FormData();
    formData.append('video', selectedFile);
    formData.append('confidence', confidence);
    formData.append('zones', zones);
    formData.append('map_width', mapWidth);
    formData.append('map_height', mapHeight);
    formData.append('language', language);
    
    try {
      const response = await fetch(`${API_BASE_URL}/videos/analyze`, { method: 'POST', body: formData });
      if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
      const data = await response.json();
      setJobId(data.job_id);
      // Immediately transition to 'processing' once the upload is confirmed.
      setJobStatus('processing'); 
    } catch (error) { 
      console.error('Error uploading video:', error); 
      setJobStatus('failed'); 
    }
  };
  
  const renderStatus = () => {
    // This logic now works correctly based on the single jobStatus state
    if (jobStatus === 'uploading') return <p><strong>Status:</strong> Uploading video...</p>;
    if (jobStatus === 'processing') return (<div><p><strong>Status:</strong> Analysis in progress...</p><progress value={jobProgress} max="100"></progress><p>{jobProgress}% complete</p></div>);
    if (jobStatus === 'completed') return <p><strong>Status:</strong> ✅ Analysis complete! Check the Analysis Report tab.</p>;
    if (jobStatus === 'failed') return <p><strong>Status:</strong> ❌ An error occurred during analysis.</p>;
    return null;
  };

  // The button's state is now also controlled ONLY by jobStatus
  const isButtonDisabled = jobStatus === 'uploading' || jobStatus === 'processing';
  const getButtonText = () => {
    if (jobStatus === 'uploading') return 'Uploading...';
    if (jobStatus === 'processing') return 'Analyzing...';
    return t('analyze_button');
  };

  return (
    <div className="tab-content">
      <h2>{t('tab_video_analysis')}</h2>
      <p>Upload a video file and configure settings to begin the safety analysis.</p>
      <div className="settings-container">
        <h3>{t('settings_header')}</h3>
        <div className="setting-item"><label htmlFor="confidence">{t('confidence_label')}: {confidence.toFixed(2)}</label><input type="range" id="confidence" min="0.1" max="0.9" step="0.05" value={confidence} onChange={(e) => setConfidence(parseFloat(e.target.value))} /></div>
        <div className="setting-item"><label htmlFor="zones">{t('zones_label')}</label><textarea id="zones" rows="3" placeholder={t('zones_placeholder')} value={zones} onChange={(e) => setZones(e.target.value)} className="zone-input" /></div>
        <div className="map-dimensions"><div className="setting-item"><label htmlFor="mapWidth">{t('map_width_label')}</label><input type="number" id="mapWidth" value={mapWidth} onChange={(e) => setMapWidth(parseInt(e.target.value, 10))} className="dimension-input" /></div><div className="setting-item"><label htmlFor="mapHeight">{t('map_height_label')}</label><input type="number" id="mapHeight" value={mapHeight} onChange={(e) => setMapHeight(parseInt(e.target.value, 10))} className="dimension-input" /></div></div>
        <div className="setting-item"><label htmlFor="language">{t('report_language_label')}</label><select id="language" value={language} onChange={(e) => setLanguage(e.target.value)} className="language-select"><option value="english">English</option><option value="russian">Russian</option><option value="uzbek">Uzbek</option></select></div>
      </div>
      <div className="upload-container">
        <input type="file" accept="video/*" onChange={handleFileChange} className="file-input" />
        <button onClick={handleUpload} disabled={isButtonDisabled} className="analyze-button">
          {getButtonText()}
        </button>
      </div>
      <div className="status-container">{renderStatus()}</div>
    </div>
  );
}

// --- Analysis Report Tab Component ---
function AnalysisReportTab({ isActive, onImageClick }) {
  const { t } = useTranslation(); 
  const [events, setEvents] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [selectedEvent, setSelectedEvent] = useState(null);

  const WS_URL = 'ws://127.0.0.1:8000/ws/live_updates';
  const { lastJsonMessage, readyState } = useWebSocket(WS_URL, { shouldReconnect: () => true });

  const fetchEvents = useCallback(async () => {
    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE_URL}/events`);
      if (!response.ok) throw new Error('Failed to fetch events.');
      setEvents(await response.json());
    } catch (error) { console.error(error); } 
    finally { setIsLoading(false); }
  }, []);

  useEffect(() => { if (isActive) fetchEvents(); }, [isActive, fetchEvents]);

  useEffect(() => {
    if (lastJsonMessage && lastJsonMessage.id) {
      setEvents((prevEvents) => [lastJsonMessage, ...prevEvents.filter(event => event.id !== lastJsonMessage.id)]);
    }
  }, [lastJsonMessage]);

  const connectionStatusKey = {
    [ReadyState.CONNECTING]: 'ws_connecting', [ReadyState.OPEN]: 'ws_connected',
    [ReadyState.CLOSING]: 'ws_closing', [ReadyState.CLOSED]: 'ws_closed',
    [ReadyState.UNINSTANTIATED]: 'ws_uninstantiated',
  }[readyState];
  
  const getSnapshotUrl = (path) => path ? `${API_BASE_URL.replace('/api/v1', '')}/${path}` : null;
  const formatDetails = useCallback((detailsString) => {
    if (!detailsString || typeof detailsString !== 'string') return "No details available.";
    try {
      const parsed = JSON.parse(detailsString); let detailText = '';
      if (parsed.violation_type) { const violationKey = `details_${parsed.violation_type.toLowerCase().replace(/\s+/g, '_')}`; detailText += `${t('details_type')}: ${t(violationKey, {fallback: parsed.violation_type})}`; } 
      else if (parsed.zone_id) { detailText += `${t('details_zone_id')}: ${parsed.zone_id}`; }
      if (parsed.duration_seconds) { if (detailText) detailText += ', '; detailText += `${t('details_duration')}: ${parsed.duration_seconds.toFixed(1)}s`; }
      return detailText || "Details not specified.";
    } catch (e) { return detailsString; }
  }, [t]);

  return (
    <div className="tab-content">
      <div className="report-header"><h2>{t('tab_analysis_report')}</h2><div className="connection-status">{t(connectionStatusKey)}</div></div>
      {isLoading && <p>{t('loading_events')}</p>}
      {!isLoading && events.length === 0 && <p>{t('no_events_found')}</p>}
      {!isLoading && events.length > 0 && (
        <div className="events-list">
          {events.map((event) => {
            const imageUrl = getSnapshotUrl(event.snapshot_path);
            const eventTypeKey = `event_type_${event.event_type.toLowerCase().replace(/\s+/g, '_')}`;
            const severityKey = `severity_${event.severity.toLowerCase()}`;
            return (
              <div key={event.id} className={`event-card clickable ${event.severity.toLowerCase()}`} onClick={() => setSelectedEvent(event)}>
                <div className="event-content">
                  <div className="event-details">
                    <div className="event-header"><span className="event-type">{t(eventTypeKey, {fallback: event.event_type})}</span><span className="event-timestamp">{new Date(event.timestamp).toLocaleString()}</span></div>
                    <div className="event-body">
                      <p><strong>{t('event_track_id')}:</strong> {event.track_id}</p>
                      <p><strong>{t('event_severity')}:</strong> {t(severityKey, {fallback: event.severity})}</p>
                      <p><strong>{t('event_details')}:</strong> {formatDetails(event.details)}</p>
                      <p><strong>{t('event_camera')}:</strong> {event.camera_id}</p>
                    </div>
                  </div>
                  {imageUrl && (<div className="event-snapshot" onClick={(e) => { e.stopPropagation(); onImageClick(imageUrl); }}><img src={imageUrl} alt={`Snapshot for event ${event.id}`} /></div>)}
                </div>
              </div>
            );
          })}
        </div>
      )}
      <EventDetailModal event={selectedEvent} onClose={() => setSelectedEvent(null)} />
    </div>
  );
}

// --- QATab Component ---
function QATab({ onImageClick }) {
  const { t, language } = useTranslation();
  const [question, setQuestion] = useState('');
  const [isQaLoading, setIsQaLoading] = useState(false);
  const [error, setError] = useState('');
  const [qaResult, setQaResult] = useState({ answer: '', data: null, snapshots: [], chartJson: null });

  const handleAskQuestion = async () => {
    if (!question.trim()) return;
    setIsQaLoading(true); setError('');
    setQaResult({ answer: '', data: null, snapshots: [], chartJson: null });
    try {
      const response = await fetch(`${API_BASE_URL}/qa/ask`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, language }),
      });
      if (!response.ok) { const errData = await response.json(); throw new Error(errData.detail || 'Failed to get answer.'); }
      const result = await response.json();
      setQaResult({
        answer: result.answer,
        data: result.data && result.data.length > 0 ? result.data : null,
        snapshots: result.snapshot_paths.map(path => `${API_BASE_URL.replace('/api/v1', '')}${path}`),
        chartJson: result.chart_json,
      });
    } catch (err) { setError(err.message); } 
    finally { setIsQaLoading(false); }
  };
  
  return (
    <div className="tab-content">
      <h2>{t('qa_header')}</h2>
      <div className="qa-container">
        <input type="text" className="question-input" placeholder={t('qa_placeholder')} value={question} onChange={(e) => setQuestion(e.target.value)} onKeyPress={(e) => e.key === 'Enter' && handleAskQuestion()} />
        <button className="ask-button" onClick={handleAskQuestion} disabled={isQaLoading}>{isQaLoading ? t('thinking_button') : t('qa_button')}</button>
        {error && <p className="error-message" style={{color: 'var(--danger-color)', marginTop: '1rem'}}>{error}</p>}
        {qaResult.answer && (<div className="answer-container"><h3>{t('qa_answer_header')}</h3><p>{qaResult.answer}</p></div>)}
        {qaResult.chartJson && <DynamicChart chartJson={qaResult.chartJson} />}
        {qaResult.snapshots.length > 0 && (<div className="snapshot-gallery" style={{marginTop: '20px'}}><h3>{t('snapshots_header')}</h3><div style={{display: 'flex', flexWrap: 'wrap', gap: '10px'}}>{qaResult.snapshots.map((url, index) => (<img key={index} src={url} alt={`Snapshot ${index}`} onClick={() => onImageClick(url)} style={{cursor: 'pointer', maxWidth: '150px', borderRadius: '8px', border: '1px solid var(--border-color)'}} />))}</div></div>)}
        {qaResult.data && <DataTable data={qaResult.data} />}
      </div>
    </div>
  );
}

// --- Main App Component ---
function App() {
  const { t, language } = useTranslation();
  const [activeTab, setActiveTab] = useState('video');
  const [zoomedImageUrl, setZoomedImageUrl] = useState(null);
  
  const handleAnalysisComplete = useCallback(() => { setActiveTab('report'); }, []);
  useEffect(() => { document.title = t('app_title'); }, [t, language]);

  return (
    <div className="App">
      <div className="main-container">
        <header className="app-header">
          <h1>🛡️ {t('app_title')}</h1>
          <nav className="tab-navigation">
            <button onClick={() => setActiveTab('video')} className={activeTab === 'video' ? 'active' : ''}>{t('tab_video_analysis')}</button>
            <button onClick={() => setActiveTab('report')} className={activeTab === 'report' ? 'active' : ''}>{t('tab_analysis_report')}</button>
            <button onClick={() => setActiveTab('qa')} className={activeTab === 'qa' ? 'active' : ''}>{t('tab_interactive_qa')}</button>
          </nav>
        </header>
        <main className="content-area">
          {activeTab === 'video' && <VideoAnalysisTab onAnalysisComplete={handleAnalysisComplete} />}
          {activeTab === 'report' && <AnalysisReportTab isActive={activeTab === 'report'} onImageClick={setZoomedImageUrl} />}
          {activeTab === 'qa' && <QATab onImageClick={setZoomedImageUrl} />}
        </main>
      </div>
      {zoomedImageUrl && (
        <div className="zoom-modal-overlay" onClick={() => setZoomedImageUrl(null)}>
          <div className="zoom-modal-content"><img src={zoomedImageUrl} alt="Zoomed snapshot" /></div>
        </div>
      )}
    </div>
  );
}

export default App;