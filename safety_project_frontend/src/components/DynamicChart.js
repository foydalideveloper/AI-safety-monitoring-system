// safety_project_frontend/src/components/DynamicChart.js

import React from 'react';
import Plot from 'react-plotly.js';

const DynamicChart = ({ chartJson }) => {
  if (!chartJson) {
    return null;
  }

  // Plotly.js expects 'data' and 'layout' objects, not a JSON string
  const chart = JSON.parse(chartJson);

  return (
    <div className="chart-container" style={{ width: '100%', marginTop: '20px' }}>
      <Plot
        data={chart.data}
        layout={chart.layout}
        useResizeHandler={true}
        style={{ width: '100%', height: '100%' }}
        config={{ responsive: true }}
      />
    </div>
  );
};

export default DynamicChart;