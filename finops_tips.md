# File: finops_tips.md
## Cloud Cost Optimization Tips

### 1. Identify and Right-Size Idle/Underutilized Resources
Many cloud resources, especially virtual machines and databases, are provisioned with more capacity than they actually use. Regularly monitor usage metrics like CPU utilization and network activity. If a resource has consistently low usage (e.g., CPU < 10%), it might be a candidate for "right-sizing," which means moving to a smaller, less expensive instance type. This can lead to significant savings.

### 2. Manage and Tag Resources Effectively
Tagging is crucial for cost visibility. A tag is a key-value pair that you can use to categorize resources. Common tags include 'owner', 'environment' (prod, dev, test), 'project', and 'cost-center'. Resources without proper tags can't be easily attributed to a team or project, leading to "unknown" or untagged costs. Implementing a tagging policy and regularly auditing for compliance is a best practice.

### 3. Leverage Reserved Instances and Savings Plans
For predictable, long-term workloads, you can save a lot of money by committing to a 1- or 3-year term. Reserved Instances (RIs) and Savings Plans (SPs) offer substantial discounts (up to 72% in some cases) in exchange for a commitment to a certain level of usage. This is particularly effective for consistent resource types like virtual machines and databases.

### 4. Monitor for Sudden Unit-Cost Increases
A sudden spike in the unit cost of a service can indicate a change in pricing, a shift to a more expensive instance type, or an error in a configuration. Regularly comparing unit costs month-over-month can help you spot these anomalies and investigate them before they lead to massive bills.

### 5. Automate Resource Shutdowns for Non-Production Environments
Resources used for development, testing, and staging don't need to run 24/7. Use automation scripts or cloud-native features to automatically shut down these resources during non-working hours (e.g., nights and weekends). This can dramatically reduce your costs for non-critical workloads.