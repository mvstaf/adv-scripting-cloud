module "mylb" {
  source              = "Azure/loadbalancer/azurerm"
  resource_group_name = "my-rg"
  name                = "lb-terraform-test"
  pip_name            = "pip-terraform-test"

  lb_port = {
    http = ["80", "Tcp", "80"]
  }

  lb_probe = {
    http = ["Tcp", "80", ""]
  }
}
