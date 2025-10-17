"""
Report Generator Service
Generates JSON and PDF reports from test execution results
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.platypus import PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

from models.schemas import ModuleExecutionResult

logger = logging.getLogger(__name__)

class ReportGenerator:
    """
    Service for generating test execution reports in JSON and PDF formats
    
    Features:
    - JSON report with detailed test results
    - PDF report with formatted tables and summaries
    - Module-wise breakdown
    - Summary statistics
    - Error analysis
    """
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        
        # Custom styles for PDF report
        self.title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=18,
            spaceAfter=30,
            textColor=colors.darkblue
        )
        
        self.heading_style = ParagraphStyle(
            'CustomHeading',
            parent=self.styles['Heading2'],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.darkblue
        )
    
    async def generate_reports(
        self, 
        execution_results: List[ModuleExecutionResult], 
        analysis_result: Dict[str, Any], 
        session_id: str
    ) -> Dict[str, str]:
        """
        Generate both JSON and PDF reports
        
        Args:
            execution_results: List of module execution results
            analysis_result: AI analysis results
            session_id: Session identifier
            
        Returns:
            Dictionary with report file paths
        """
        
        logger.info(f"Generating reports for session: {session_id}")
        
        try:
            # Generate JSON report
            json_report_path = await self._generate_json_report(
                execution_results, analysis_result, session_id
            )
            
            # Generate PDF report
            pdf_report_path = await self._generate_pdf_report(
                execution_results, analysis_result, session_id
            )
            
            report_paths = {
                "json": json_report_path,
                "pdf": pdf_report_path
            }
            
            logger.info(f"Reports generated successfully for session: {session_id}")
            return report_paths
            
        except Exception as e:
            logger.error(f"Report generation failed for session {session_id}: {str(e)}")
            raise
    
    async def _generate_json_report(
        self, 
        execution_results: List[ModuleExecutionResult], 
        analysis_result: Dict[str, Any], 
        session_id: str
    ) -> str:
        """Generate detailed JSON report"""
        
        # Calculate summary statistics
        total_modules = len(execution_results)
        completed_modules = len([r for r in execution_results if r.status == "completed"])
        failed_modules = len([r for r in execution_results if r.status == "failed"])
        partial_modules = len([r for r in execution_results if r.status == "partial"])
        
        total_requests = sum(r.total_requests for r in execution_results)
        total_passed = sum(r.passed_requests for r in execution_results)
        total_failed = sum(r.failed_requests for r in execution_results)
        total_duration = sum(r.duration for r in execution_results)
        
        # Prepare detailed report data
        report_data = {
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total_modules": total_modules,
                "completed_modules": completed_modules,
                "failed_modules": failed_modules,
                "partial_modules": partial_modules,
                "total_requests": total_requests,
                "total_passed_requests": total_passed,
                "total_failed_requests": total_failed,
                "total_duration_seconds": total_duration,
                "success_rate_percentage": (total_passed / total_requests * 100) if total_requests > 0 else 0,
                "module_success_rate_percentage": (completed_modules / total_modules * 100) if total_modules > 0 else 0
            },
            "ai_analysis": {
                "analysis_summary": analysis_result.get("analysis_summary", ""),
                "module_flows": [
                    {
                        "module_name": mf.module_name,
                        "description": mf.description,
                        "requests": mf.requests,
                        "dependencies": mf.dependencies,
                        "estimated_duration": mf.estimated_duration
                    }
                    for mf in analysis_result.get("module_flows", [])
                ]
            },
            "module_results": [],
            "failed_requests": [],
            "performance_metrics": {}
        }
        
        # Add module execution results
        for result in execution_results:
            module_data = {
                "module_name": result.module_name,
                "collection_path": result.collection_path,
                "status": result.status,
                "start_time": result.start_time.isoformat(),
                "end_time": result.end_time.isoformat(),
                "duration_seconds": result.duration,
                "total_requests": result.total_requests,
                "passed_requests": result.passed_requests,
                "failed_requests": result.failed_requests,
                "success_rate": (result.passed_requests / result.total_requests * 100) if result.total_requests > 0 else 0,
                "test_results": [
                    {
                        "request_name": tr.request_name,
                        "status": tr.status,
                        "response_code": tr.response_code,
                        "response_time_ms": tr.response_time,
                        "assertions": tr.assertions,
                        "error_message": tr.error_message
                    }
                    for tr in result.test_results
                ],
                "error_message": result.error_message,
                "newman_output_preview": result.newman_output[:1000] if result.newman_output else None
            }
            report_data["module_results"].append(module_data)
            
            # Collect failed requests for analysis
            for test_result in result.test_results:
                if test_result.status == "failed":
                    report_data["failed_requests"].append({
                        "module": result.module_name,
                        "request_name": test_result.request_name,
                        "error_message": test_result.error_message,
                        "response_code": test_result.response_code
                    })
        
        # Add performance metrics
        if execution_results:
            response_times = []
            for result in execution_results:
                for test_result in result.test_results:
                    if test_result.response_time:
                        response_times.append(test_result.response_time)
            
            if response_times:
                report_data["performance_metrics"] = {
                    "average_response_time_ms": sum(response_times) / len(response_times),
                    "min_response_time_ms": min(response_times),
                    "max_response_time_ms": max(response_times),
                    "total_requests_with_timing": len(response_times)
                }
        
        # Save JSON report
        report_path = f"reports/json/{session_id}_report.json"
        Path("reports/json").mkdir(parents=True, exist_ok=True)
        
        with open(report_path, 'w') as f:
            json.dump(report_data, f, indent=2, default=str)
        
        logger.info(f"JSON report saved: {report_path}")
        return report_path
    
    async def _generate_pdf_report(
        self, 
        execution_results: List[ModuleExecutionResult], 
        analysis_result: Dict[str, Any], 
        session_id: str
    ) -> str:
        """Generate formatted PDF report"""
        
        report_path = f"reports/pdf/{session_id}_report.pdf"
        Path("reports/pdf").mkdir(parents=True, exist_ok=True)
        
        # Create PDF document
        doc = SimpleDocTemplate(report_path, pagesize=A4, rightMargin=72, leftMargin=72,
                               topMargin=72, bottomMargin=18)
        
        # Build story (content)
        story = []
        
        # Title
        story.append(Paragraph("Integration Testing Report", self.title_style))
        story.append(Spacer(1, 12))
        
        # Session information
        story.append(Paragraph("Session Information", self.heading_style))
        session_info = [
            ["Session ID:", session_id],
            ["Generated At:", datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
            ["Total Modules:", str(len(execution_results))]
        ]
        
        session_table = Table(session_info, colWidths=[2*inch, 4*inch])
        session_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(session_table)
        story.append(Spacer(1, 20))
        
        # Executive Summary
        story.append(Paragraph("Executive Summary", self.heading_style))
        
        total_modules = len(execution_results)
        completed_modules = len([r for r in execution_results if r.status == "completed"])
        failed_modules = len([r for r in execution_results if r.status == "failed"])
        total_requests = sum(r.total_requests for r in execution_results)
        total_passed = sum(r.passed_requests for r in execution_results)
        total_duration = sum(r.duration for r in execution_results)
        
        summary_data = [
            ["Metric", "Value"],
            ["Total Modules", str(total_modules)],
            ["Completed Modules", str(completed_modules)],
            ["Failed Modules", str(failed_modules)],
            ["Total Requests", str(total_requests)],
            ["Passed Requests", str(total_passed)],
            ["Success Rate", f"{(total_passed/total_requests*100):.1f}%" if total_requests > 0 else "0%"],
            ["Total Duration", f"{total_duration:.2f} seconds"]
        ]
        
        summary_table = Table(summary_data, colWidths=[3*inch, 2*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 20))
        
        # Module Details
        story.append(Paragraph("Module Execution Details", self.heading_style))
        
        for result in execution_results:
            # Module header
            module_title = f"Module: {result.module_name}"
            story.append(Paragraph(module_title, self.styles['Heading3']))
            
            # Module summary
            module_data = [
                ["Status", result.status.upper()],
                ["Duration", f"{result.duration:.2f} seconds"],
                ["Total Requests", str(result.total_requests)],
                ["Passed", str(result.passed_requests)],
                ["Failed", str(result.failed_requests)],
                ["Success Rate", f"{(result.passed_requests/result.total_requests*100):.1f}%" if result.total_requests > 0 else "0%"]
            ]
            
            module_table = Table(module_data, colWidths=[2*inch, 2*inch])
            module_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
            ]))
            story.append(module_table)
            
            # Request details if there are failures
            failed_tests = [tr for tr in result.test_results if tr.status == "failed"]
            if failed_tests:
                story.append(Spacer(1, 10))
                story.append(Paragraph("Failed Requests:", self.styles['Heading4']))
                
                for test in failed_tests[:5]:  # Limit to 5 failed tests per module
                    error_text = f"• {test.request_name}"
                    if test.response_code:
                        error_text += f" (HTTP {test.response_code})"
                    if test.error_message:
                        error_text += f": {test.error_message[:100]}..."
                    
                    story.append(Paragraph(error_text, self.styles['Normal']))
            
            story.append(Spacer(1, 15))
        
        # Add AI Analysis Summary
        if analysis_result.get("analysis_summary"):
            story.append(PageBreak())
            story.append(Paragraph("AI Analysis Summary", self.heading_style))
            
            analysis_text = analysis_result["analysis_summary"].replace('\n', '<br/>')
            story.append(Paragraph(analysis_text, self.styles['Normal']))
        
        # Build PDF
        doc.build(story)
        
        logger.info(f"PDF report saved: {report_path}")
        return report_path