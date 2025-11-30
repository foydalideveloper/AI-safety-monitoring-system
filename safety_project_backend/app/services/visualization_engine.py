# safety_project_backend/app/services/visualization_engine.py
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import logging
from typing import Optional
from i18n import TRANSLATIONS
import re

class SmartVisualizationEngine:
    """
    Enhanced visualization engine with intelligent chart selection and complete translation support.
    """
    
    def __init__(self):
        # Keywords that indicate time-based patterns
        self.time_keywords = ['hour', 'day', 'week', 'month', 'time', 'trend', 'timeline', 'date', 'timestamp']
        # Keywords that indicate categorical breakdowns
        self.breakdown_keywords = ['breakdown', 'group', 'distribution', 'compare', 'by']
        # Keywords that indicate preference for bar charts
        self.bar_keywords = ['day_of_week', 'camera', 'location', 'shift', 'department', 'zone', 'employee']
        
    def _t(self, key: str, language: str = "english") -> str:
        """Enhanced translation with fallback support."""
        lang = language.lower()
        safe_key = key.lower().replace(' ', '_').replace('-', '_')
        lang_dict = TRANSLATIONS.get(lang, TRANSLATIONS.get("english", {}))
        
        # Try exact match first
        if safe_key in lang_dict:
            return lang_dict[safe_key]
        
        # Try original key
        if key.lower() in lang_dict:
            return lang_dict[key.lower()]
        
        # Fallback to readable format
        return key.replace('_', ' ').title()

    def _apply_professional_template(self, fig: go.Figure, title: str) -> go.Figure:
        """Applies a clean, professional Plotly theme with proper layout."""
        fig.update_layout(
            title=dict(
                text=f"<b>{title}</b>", 
                x=0.5, 
                xanchor='center',
                font=dict(size=18, family="Arial, sans-serif", color="#1e293b")
            ),
            paper_bgcolor="white",
            plot_bgcolor="#f8fafc",
            font=dict(family="Arial, sans-serif", size=12, color="#334155"),
            xaxis=dict(
                gridcolor="#e2e8f0", 
                zeroline=False, 
                title_font=dict(size=14, color="#475569"),
                showline=True,
                linecolor="#cbd5e1"
            ),
            yaxis=dict(
                gridcolor="#e2e8f0", 
                zeroline=False, 
                title_font=dict(size=14, color="#475569"),
                showline=True,
                linecolor="#cbd5e1"
            ),
            margin=dict(l=60, r=40, t=80, b=60),
            legend=dict(
                orientation="h", 
                yanchor="bottom", 
                y=1.02, 
                xanchor="right", 
                x=1,
                font=dict(size=11)
            ),
            hovermode='closest'
        )
        return fig

    def _get_severity_color_map(self, language: str) -> dict:
        """Returns a color map for severity levels in any language."""
        return {
            # English
            "High": "#ef4444",
            "Medium": "#f59e0b", 
            "Low": "#10b981",
            # Russian
            self._t("High", language): "#ef4444",
            self._t("Medium", language): "#f59e0b",
            self._t("Low", language): "#10b981",
            # Uzbek
            "Yuqori": "#ef4444",
            "O'rtacha": "#f59e0b",
            "Past": "#10b981",
            # Translated versions
            "Высокая": "#ef4444",
            "Средняя": "#f59e0b",
            "Низкая": "#10b981"
        }

    def _is_time_series(self, df: pd.DataFrame) -> Optional[tuple[str, str]]:
        """Detects if data represents a time series."""
        # Exclude day_of_week from time series detection
        excluded_patterns = ['day_of_week', 'day_name', 'weekday']
    
        # Look for time-related columns
        time_col = None
        for col in df.columns:
            col_lower = col.lower()
            # Skip if it's day_of_week or similar
            if any(pattern in col_lower for pattern in excluded_patterns):
                continue
            # Check if it's a real time column
            if any(k in col_lower for k in ['hour', 'date', 'time', 'timestamp', 'month', 'year']):
                time_col = col
                break
    
        if not time_col:
            return None
    
        # Find numeric column (preferably 'count' or similar)
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
        numeric_cols = [col for col in numeric_cols if col.lower() not in ['id', 'track_id']]
    
        if len(numeric_cols) >= 1:
            # Prefer 'count' or 'event_count' columns
            count_col = next(
                (c for c in numeric_cols if 'count' in c.lower()), 
                numeric_cols[0]
            )
            return time_col, count_col
    
        return None

    def _is_categorical_numeric(self, df: pd.DataFrame) -> Optional[tuple[str, str]]:
        """Detects categorical breakdown data."""
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
        numeric_cols = [col for col in numeric_cols if col.lower() not in ['id', 'track_id']]
        
        cat_cols = df.select_dtypes(include=["object", "string", "category"]).columns.tolist()
        
        if len(cat_cols) == 1 and len(numeric_cols) == 1:
            return cat_cols[0], numeric_cols[0]
        
        return None

    def _should_use_bar_chart(self, cat_col: str, user_question: str, df: pd.DataFrame) -> bool:
        """
        Determines if a bar chart is more appropriate than a pie chart.
        """
        # Always use bar for day_of_week, camera, zones
        if any(keyword in cat_col.lower() for keyword in self.bar_keywords):
            return True
        
        # Use bar if question mentions comparison or breakdown by these categories
        if any(keyword in user_question.lower() for keyword in self.bar_keywords):
            return True
        
        # Use bar if more than 5 categories
        if len(df) > 5:
            return True
        
        # Use bar if question explicitly asks for "bar chart"
        if 'bar' in user_question.lower():
            return True
        
        # Use bar for trends/comparisons
        if any(word in user_question.lower() for word in ['compare', 'trend', 'over time']):
            return True
        
        return False

    def _translate_dataframe_values(self, df: pd.DataFrame, cat_col: str, language: str) -> pd.DataFrame:
        """Translates all categorical values in a dataframe column."""
        df_copy = df.copy()
        
        if pd.api.types.is_string_dtype(df_copy[cat_col]) or pd.api.types.is_object_dtype(df_copy[cat_col]):
            df_copy[cat_col] = df_copy[cat_col].apply(
                lambda x: self._t(str(x), language) if pd.notna(x) else x
            )
        
        return df_copy

    def _create_translated_labels(self, cat_col: str, num_col: str, language: str) -> dict:
        """Creates a dictionary of translated axis labels."""
        return {
            cat_col: self._t(cat_col, language),
            num_col: self._t(num_col, language)
        }

    def generate_chart_json(self, df: pd.DataFrame, user_question: str = "", language: str = "english") -> Optional[str]:
        """
        Main method to generate chart JSON with intelligent type selection and full translation.
        """
        # Validation
        if df.empty or len(df.columns) < 2:
            return None
        
        if 'error' in str(df.columns[0]).lower():
            return None
        
        df_copy = df.copy()
        fig = None
        
        try:
            # PRIORITY 1: Time Series Detection (Line Charts)
            ts_cols = self._is_time_series(df_copy)
            if ts_cols:
                time_col, num_col = ts_cols
                
                # Translate title and labels
                title = self._t('chart_title_trend', language).format(
                    item=self._t(num_col, language)
                )
                
                # Convert to datetime and sort
                # Intelligent flexible datetime parsing
                # Convert to datetime safely (flexible parsing)
                try:
                    df_copy[time_col] = pd.to_datetime(df_copy[time_col], errors="coerce")
                except:
                    df_copy[time_col] = pd.to_datetime(
                        df_copy[time_col].astype(str),
                        errors="coerce",
                        infer_datetime_format=True
                    )

                # Convert to datetime safely
                df_copy[time_col] = pd.to_datetime(df_copy[time_col], errors="coerce")

                # If still invalid, try fallback parsing
                if df_copy[time_col].isna().all():
                    df_copy[time_col] = df_copy[time_col].astype(str)
                # Remove the dt.date conversion - keep datetime objects
                df_copy = df_copy.sort_values(by=time_col)
                                                
                # Create translated labels
                labels = self._create_translated_labels(time_col, num_col, language)
                
                # Create line chart
                fig = px.line(
                    df_copy, 
                    x=time_col, 
                    y=num_col, 
                    markers=True,
                    title=title,
                    labels=labels
                )
                
                # Style the line
                fig.update_traces(
                    line_color='#2563eb',
                    line_width=3,
                    marker=dict(size=8, color='#1e40af'),
                    hovertemplate=f'<b>{labels[time_col]}</b>: %{{x}}<br><b>{labels[num_col]}</b>: %{{y}}<extra></extra>'
                )
            
            # PRIORITY 2: Categorical Breakdown (Bar or Pie)
            cat_num_cols = self._is_categorical_numeric(df_copy)
            if not fig and cat_num_cols:
                cat_col, num_col = cat_num_cols
                
                # Translate the categorical data FIRST
                df_copy = self._translate_dataframe_values(df_copy, cat_col, language)
                
                # Create title
                title = self._t('chart_title_breakdown', language).format(
                    category=self._t(cat_col, language)
                )
                
                # Get color map for severity
                color_map = self._get_severity_color_map(language)
                
                # Create translated labels
                labels = self._create_translated_labels(cat_col, num_col, language)
                
                # SMART CHART SELECTION
                use_bar = self._should_use_bar_chart(cat_col, user_question, df_copy)
                
                if use_bar:
                    # BAR CHART
                    fig = px.bar(
                        df_copy,
                        x=cat_col,
                        y=num_col,
                        title=title,
                        text_auto=True,
                        color=cat_col,
                        color_discrete_map=color_map,
                        labels=labels
                    )
                    
                    # Enhanced bar styling
                    fig.update_traces(
                        textposition='outside',
                        textfont=dict(size=12, color="#1e293b"),
                        marker_line=dict(width=1.5, color='#334155'),
                        hovertemplate=f'<b>{labels[cat_col]}</b>: %{{x}}<br><b>{labels[num_col]}</b>: %{{y}}<extra></extra>'
                    )
                    
                    fig.update_layout(
                        showlegend=False,
                        xaxis_title=labels[cat_col],
                        yaxis_title=labels[num_col]
                    )
                    
                else:
                    # PIE CHART (only for true composition questions)
                    fig = px.pie(
                        df_copy,
                        names=cat_col,
                        values=num_col,
                        title=title,
                        hole=0.4,
                        color=cat_col,
                        color_discrete_map=color_map
                    )
                    
                    # Translate pie chart labels
                    fig.update_traces(
                        textposition='inside',
                        textinfo='percent+label',
                        textfont=dict(size=12),
                        hovertemplate='<b>%{label}</b><br>' + f'{labels[num_col]}: %{{value}}<br>Percentage: %{{percent}}<extra></extra>'
                    )
            
            # Apply professional theme and return
            if fig:
                themed_fig = self._apply_professional_template(fig, title)
                return themed_fig.to_json()
        
        except Exception as e:
            logging.error(f"Chart generation failed: {e}", exc_info=True)
            return None
        
        return None
