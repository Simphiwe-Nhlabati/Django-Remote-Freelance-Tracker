# Remote Freelance Tracker API v1

## Overview

This API provides endpoints for managing projects, invitations, freelancer requests, roles, milestones, and activities in the Remote Freelance Tracker application.

## Authentication

The API uses token-based authentication. To authenticate, include the token in the Authorization header of your requests:

```
Authorization: Token your_token_here
```

## Endpoints

### Projects

- `GET /api/v1/projects/` - List all projects (filtered by user role)
- `POST /api/v1/projects/` - Create a new project (client only)
- `GET /api/v1/projects/{id}/` - Retrieve a specific project
- `PUT /api/v1/projects/{id}/` - Update a project (client owner only)
- `DELETE /api/v1/projects/{id}/` - Delete a project (client owner only)
- `GET /api/v1/projects/{id}/activities/` - List all activities for a project
- `GET /api/v1/projects/{id}/milestones/` - List all milestones for a project
- `GET /api/v1/projects/{id}/roles/` - List all roles for a project
- `GET /api/v1/projects/{id}/invitations/` - List all invitations for a project
- `GET /api/v1/projects/{id}/requests/` - List all freelancer requests for a project

### Invitations

- `GET /api/v1/invitations/` - List all invitations (filtered by user role)
- `POST /api/v1/invitations/` - Create a new invitation (client only)
- `GET /api/v1/invitations/{id}/` - Retrieve a specific invitation
- `DELETE /api/v1/invitations/{id}/` - Delete an invitation (client owner only)
- `GET /api/v1/invitations/pending/` - List all pending invitations for the current user
- `POST /api/v1/invitations/{id}/accept/` - Accept an invitation (freelancer only)
- `POST /api/v1/invitations/{id}/decline/` - Decline an invitation (freelancer only)

### Freelancer Requests

- `GET /api/v1/requests/` - List all freelancer requests (filtered by user role)
- `POST /api/v1/requests/` - Create a new freelancer request (freelancer only)
- `GET /api/v1/requests/{id}/` - Retrieve a specific freelancer request
- `DELETE /api/v1/requests/{id}/` - Delete a freelancer request (request sender only)
- `GET /api/v1/requests/pending/` - List all pending freelancer requests for the current user
- `POST /api/v1/requests/{id}/approve/` - Approve a freelancer request (client owner only)
- `POST /api/v1/requests/{id}/reject/` - Reject a freelancer request (client owner only)

### Roles

- `GET /api/v1/roles/` - List all roles (filtered by user role)
- `POST /api/v1/roles/` - Create a new role (client owner only)
- `GET /api/v1/roles/{id}/` - Retrieve a specific role
- `PUT /api/v1/roles/{id}/` - Update a role (client owner only)
- `DELETE /api/v1/roles/{id}/` - Delete a role (client owner only)

### Milestones

- `GET /api/v1/milestones/` - List all milestones (filtered by user role)
- `POST /api/v1/milestones/` - Create a new milestone (client owner only)
- `GET /api/v1/milestones/{id}/` - Retrieve a specific milestone
- `PUT /api/v1/milestones/{id}/` - Update a milestone (client owner only)
- `DELETE /api/v1/milestones/{id}/` - Delete a milestone (client owner only)

### Activities

- `GET /api/v1/activities/` - List all activities (filtered by user role)
- `GET /api/v1/activities/{id}/` - Retrieve a specific activity

## Response Format

All responses are in JSON format. List endpoints return paginated results with links to next and previous pages.

## Error Handling

The API returns appropriate HTTP status codes and error messages in case of errors:

- `400 Bad Request` - Invalid request parameters
- `401 Unauthorized` - Authentication required
- `403 Forbidden` - Permission denied
- `404 Not Found` - Resource not found
- `500 Internal Server Error` - Server error

## Examples

### Creating a Project (Client)

```json
POST /api/v1/projects/

{
  "title": "E-commerce Website",
  "description": "Build an e-commerce website with product catalog, shopping cart, and payment integration.",
  "budget": 5000.00,
  "deadline": "2023-12-31T23:59:59Z",
  "status": "OPEN"
}
```

### Accepting an Invitation (Freelancer)

```
POST /api/v1/invitations/123/accept/
```

### Creating a Milestone (Client)

```json
POST /api/v1/milestones/

{
  "project": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Frontend Implementation",
  "description": "Complete the frontend implementation of the website.",
  "due_date": "2023-11-15T23:59:59Z",
  "status": "PENDING"
}
```