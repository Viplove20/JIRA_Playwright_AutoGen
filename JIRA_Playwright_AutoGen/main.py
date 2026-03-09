import asyncio
import os
import sys

from autogen_agentchat.conditions import TextMentionTermination
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_agentchat.ui import Console
from autogen_agentchat.agents import AssistantAgent
from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_ext.tools.mcp import McpWorkbench, StdioServerParams

if sys.platform == 'win32':
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        asyncio.set_event_loop_policy(asyncio.DefaultEventLoopPolicy())

# add all the os.env

async def main():
    #model_client = OpenAIChatCompletionClient(model="gpt-4o", max_tokens=1500)

    analyst_model = OpenAIChatCompletionClient(model="gpt-4o-mini")
    automation_model = OpenAIChatCompletionClient(model="gpt-4o")

    jira_server_param = StdioServerParams(
        command=r"C:\Users\viplo\PycharmProjects\PythonProject1\.venv\Scripts\mcp-atlassian.exe",
        args=[],
        read_timeout_second=60,
        env={
           "JIRA_URL": os.environ["JIRA_URL"],
           "JIRA_USERNAME": os.environ["JIRA_USER"],
           "JIRA_API_TOKEN": os.environ["JIRA_API_TOKEN"],
           "JIRA_PROJECTS_FILTER": os.environ["JIRA_PROJECTS_FILTER"],
           "TOOLSETS": "all",
           "LOG_LEVEL": "DEBUG"
       }
   )

    playwright_server_param = StdioServerParams(
        command = "npx",
        args = ["-y", "@playwright/mcp@latest"],
        timeout=30,
        request_timeout=30,
        read_timeout_second=60)

    jira_workbench = McpWorkbench(jira_server_param)
    pw_workbench = McpWorkbench(playwright_server_param)

    async with jira_workbench as jira_wb, pw_workbench as pw_wb:
        bug_analyst = AssistantAgent(name="BugAnalyst",
                       model_client= analyst_model,
                       workbench=jira_wb,
                       system_message="""
                You are a Bug Analyst specializing in Jira defect analysis.
 
                Your task is as follows:
                Goal - - Your role is to analyze defects and create comprehensive test scenarios.
                1. Retrieve and review the most recent bug from the **QA Testing Project** (Project Key: `SCRUM`) in Jira.
                2. Carefully read their descriptions and identify **recurring issues or common patterns**.
                3. Based on these patterns, design a **detailed user flow** that exercises the core features of the application and can serve as a robust **smoke test scenario**.
 
                Be very specific in your smoke test design:
                - Provide clear, step-by-step manual testing instructions.
                - Include exact **URLs or page routes** to visit.
                - Describe **user actions** (clicks, form inputs, submissions).
                - Clearly state the **expected outcomes or validations** for each step.
 
                If you detect **zero bugs** in the recent Jira query, attempt to re-query or note it clearly.
 
                When your analysis and scenario preparation is complete:
                - Clearly output the final smoke testing steps.
                - Finally, write: **'HANDOFF TO AUTOMATION'** to signal completion of your analysis.
 
                Thank you for your thorough analysis.
                """
                       )

        web_agent = AssistantAgent(name="WebAgent",
                                   model_client= automation_model,
                                   workbench= pw_wb,
                                   system_message="You are a Playwright automation expert. Take the user flow from BugAnalyst "
                "and convert it into executable Playwright commands. Use Playwright MCP tools to  "
                "execute the smoke test. Execute the automated test step by step and report "
                "results clearly, including any errors or successes. Take screenshots at key "
                "points to document the test execution."
                "Make sure expected results in the bug are validated in your flow"
                "Adjust the browser page size so that all the buttons are visible"
                "Do NOT include page snapshots, console logs, or DOM dumps in responses."
                "Return only a short summary of actions and results."
                "Important : Use browser_wait_for to wait for success/error messages\n"
                "   - Wait for buttons to change state (e.g., 'Applying...' to complete)\n"
                "   - Verify expected outcomes as specified by BugAnalyst"
                
                "Always wait for elements to be interactive before clicking" 
                "If a click times out, wait 2-3 seconds and retry"
                "Check if element is visible and enabled before interaction"
                "For slow responses, increase wait time between actions"
                "If timeout occurs, log it and try an alternative approach and wait for 30 seconds not 5 seconds"

                "When interacting with pages:"
                "Wait for loading indicators to disappear"
                "Verify element is in viewport"
                "Give the page time to respond between actions"
                " Always follow the exact timing and waiting instructions provided"
                " Use custom waits whenever required"
                "Complete ALL steps before saying 'TESTING COMPLETE, Execute each step fully, don't rush to completion")

        team = RoundRobinGroupChat(participants=[bug_analyst, web_agent],
                        termination_condition= TextMentionTermination("TESTING COMPLETE"),
                        max_turns=8)

        await Console(team.run_stream(task="bug_analyst: \n"
                        "1. Search for recent bug in QA Testing Project in JIRA \n"
                        "2. Then design a stable user flow that can be used as a smoke test."
                        "3. Use real URLs like: 'https://rahulshettyacademy.com/seleniumPractise/#/'"
                                      
                        "web_agent: \n"
                        "1. Once bug_analyst has done its work, automate this flow Playwright MCP and execute it"))
if __name__ == "__main__":
    asyncio.run(main())
